"""Ragas LLM-as-a-Judge adapter for VH-RAG experiment predictions."""

from __future__ import annotations

import json
import math
import os
import time
import warnings
from pathlib import Path
from typing import Any

from ragas import EvaluationDataset, SingleTurnSample, evaluate
from ragas.run_config import RunConfig

with warnings.catch_warnings():
    warnings.simplefilter("ignore", DeprecationWarning)
    from ragas.metrics import (
        Faithfulness,
        LLMContextPrecisionWithReference,
        LLMContextRecall,
        ResponseRelevancy,
    )


RAGAS_METRICS = (
    "faithfulness",
    "answer_relevancy",
    "llm_context_precision_with_reference",
    "context_recall",
)


def build_dataset(predictions: list[dict[str, Any]]) -> EvaluationDataset:
    """Map outputs to Ragas while limiting context count and token-bearing length."""
    samples = [
        SingleTurnSample(
            user_input=str(item["question"]),
            response=str(item.get("answer", "")),
            retrieved_contexts=[
                str(value)[:2000] for value in item.get("retrieved_contexts", [])[:3]
            ],
            reference_contexts=[
                str(value)[:2000] for value in item.get("gold_contexts", [])[:3]
            ],
            reference=str(item.get("reference_answer", "")),
        )
        for item in predictions
    ]
    return EvaluationDataset(samples=samples)


def _load_cache(path: Path | None) -> dict[str, dict[str, Any]]:
    if path is None or not path.exists():
        return {}
    cached: dict[str, dict[str, Any]] = {}
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                row = json.loads(line)
                cached[str(row["id"])] = row
    return cached


def _append_cache(path: Path | None, row: dict[str, Any]) -> None:
    if path is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")


def _finite_score(value: Any) -> float | None:
    try:
        score = float(value)
    except (TypeError, ValueError):
        return None
    return score if math.isfinite(score) else None


def _make_metrics() -> dict[str, Any]:
    relevancy = ResponseRelevancy()
    relevancy.strictness = 1
    return {
        "faithfulness": Faithfulness(),
        "answer_relevancy": relevancy,
        "llm_context_precision_with_reference": LLMContextPrecisionWithReference(),
        "context_recall": LLMContextRecall(),
    }


def _build_record(
    sample_id: str,
    scores: dict[str, float | None],
    attempts_by_metric: dict[str, int],
    errors: list[str],
) -> dict[str, Any]:
    failed_metrics = [metric for metric, score in scores.items() if score is None]
    return {
        "id": sample_id,
        **scores,
        "attempts": max(attempts_by_metric.values(), default=1),
        "attempts_by_metric": attempts_by_metric,
        "failed_metrics": failed_metrics,
        "complete": not failed_metrics,
        "error": "; ".join(errors[-8:]) if failed_metrics else None,
    }


def _refresh_async_client(llm: Any) -> None:
    """Reset ChatOpenAI's cached AsyncOpenAI client to avoid 'Event loop is closed' across Ragas runs."""
    inner = getattr(llm, "langchain_llm", None)
    if inner is None or not hasattr(inner, "root_async_client"):
        return
    try:
        import openai

        api_key = getattr(inner, "openai_api_key", None)
        if hasattr(api_key, "get_secret_value"):
            api_key = api_key.get_secret_value()
        base_url = getattr(inner, "openai_api_base", None)
        timeout = getattr(inner, "request_timeout", None)
        max_retries = getattr(inner, "max_retries", 1)
        client_kwargs: dict[str, Any] = {
            "api_key": api_key or "ollama",
            "max_retries": max_retries if max_retries is not None else 1,
        }
        if base_url:
            client_kwargs["base_url"] = base_url
        if timeout is not None:
            client_kwargs["timeout"] = timeout
        new_root = openai.AsyncOpenAI(**client_kwargs)
        inner.root_async_client = new_root
        inner.async_client = new_root.chat.completions
    except Exception:
        pass


def _evaluate_missing_metrics(
    prediction: dict[str, Any],
    existing: dict[str, Any] | None,
    *,
    llm: Any,
    embeddings: Any | None,
    max_attempts: int = 2,
) -> dict[str, Any]:
    """Retry only metrics that are still None instead of re-evaluating all four."""
    scores: dict[str, float | None] = {
        metric: _finite_score((existing or {}).get(metric)) for metric in RAGAS_METRICS
    }
    attempts_by_metric: dict[str, int] = dict(
        (existing or {}).get("attempts_by_metric") or {}
    )
    missing = [metric for metric in RAGAS_METRICS if scores[metric] is None]
    if not missing:
        return _build_record(str(prediction["id"]), scores, attempts_by_metric, [])

    metric_objects = _make_metrics()
    errors: list[str] = []
    delay = float(os.getenv("RAGAS_RETRY_DELAY_SECONDS", "2.0"))
    max_workers = max(1, int(os.getenv("RAGAS_MAX_WORKERS", "4")))
    dataset = build_dataset([prediction])

    for attempt in range(1, max_attempts + 1):
        still_missing = [metric for metric in missing if scores[metric] is None]
        if not still_missing:
            break
        for metric in still_missing:
            attempts_by_metric[metric] = attempts_by_metric.get(metric, 0) + 1
        print(
            f"[ragas] retry {prediction['id']} metrics={still_missing} attempt {attempt}",
            flush=True,
        )
        _refresh_async_client(llm)
        try:
            result = evaluate(
                dataset=dataset,
                metrics=[metric_objects[metric] for metric in still_missing],
                llm=llm,
                embeddings=embeddings,
                batch_size=len(still_missing),
                show_progress=False,
                raise_exceptions=False,
                run_config=RunConfig(
                    timeout=int(os.getenv("RAGAS_TASK_TIMEOUT_SECONDS", "60")),
                    max_retries=int(os.getenv("RAGAS_TASK_MAX_RETRIES", "1")),
                    max_wait=int(os.getenv("RAGAS_TASK_MAX_WAIT_SECONDS", "15")),
                    max_workers=min(max_workers, len(still_missing)),
                ),
            )
            row = result.to_pandas().iloc[0].to_dict()
            for metric in still_missing:
                value = _finite_score(row.get(metric))
                if value is not None:
                    scores[metric] = value
                else:
                    errors.append(f"{metric}: NaN on retry {attempt}")
        except Exception as exc:
            errors.append(f"retry {attempt}: {type(exc).__name__}: {exc}")
        if attempt < max_attempts and any(scores[m] is None for m in missing):
            time.sleep(delay * attempt)

    return _build_record(str(prediction["id"]), scores, attempts_by_metric, errors)


def _evaluate_mini_batch(
    batch: list[dict[str, Any]],
    *,
    llm: Any,
    embeddings: Any | None,
    max_workers: int,
) -> list[dict[str, Any]]:
    """Evaluate all 4 metrics together in one Ragas call for a mini-batch."""
    metric_objects = list(_make_metrics().values())
    rows_by_index: list[dict[str, Any]] = [{} for _ in batch]
    batch_error: str | None = None
    _refresh_async_client(llm)
    try:
        result = evaluate(
            dataset=build_dataset(batch),
            metrics=metric_objects,
            llm=llm,
            embeddings=embeddings,
            batch_size=len(batch),
            show_progress=False,
            raise_exceptions=False,
            run_config=RunConfig(
                timeout=int(os.getenv("RAGAS_TASK_TIMEOUT_SECONDS", "60")),
                max_retries=int(os.getenv("RAGAS_TASK_MAX_RETRIES", "1")),
                max_wait=int(os.getenv("RAGAS_TASK_MAX_WAIT_SECONDS", "15")),
                max_workers=max_workers,
            ),
        )
        frame = result.to_pandas()
        rows_by_index = [frame.iloc[idx].to_dict() for idx in range(len(batch))]
    except Exception as exc:
        batch_error = f"batch: {type(exc).__name__}: {exc}"

    records: list[dict[str, Any]] = []
    for prediction, row in zip(batch, rows_by_index, strict=True):
        scores = {metric: _finite_score(row.get(metric)) for metric in RAGAS_METRICS}
        attempts_by_metric = {metric: 1 for metric in RAGAS_METRICS}
        errors = (
            [batch_error]
            if batch_error
            else [
                f"{metric}: NaN in mini-batch"
                for metric, val in scores.items()
                if val is None
            ]
        )
        record = _build_record(
            str(prediction["id"]), scores, attempts_by_metric, errors
        )
        if not record["complete"]:
            max_retry = max(0, int(os.getenv("RAGAS_MAX_RETRY_ATTEMPTS", "2")))
            if max_retry > 0:
                record = _evaluate_missing_metrics(
                    prediction,
                    record,
                    llm=llm,
                    embeddings=embeddings,
                    max_attempts=max_retry,
                )
        records.append(record)
    return records


def _aggregate(values: list[float | None]) -> float | None:
    valid = [value for value in values if value is not None]
    return sum(valid) / len(valid) if valid else None


def evaluate_ragas_batch(
    predictions: list[dict[str, Any]],
    *,
    llm: Any,
    embeddings: Any | None = None,
    batch_size: int = 8,
    show_progress: bool = True,
    cache_path: Path | None = None,
    resume: bool = True,
) -> dict[str, Any]:
    """Judge in fast mini-batches (all 4 metrics at once), retry only NaNs, and checkpoint."""
    del show_progress
    if not predictions:
        return {
            "overall": {metric: 0.0 for metric in RAGAS_METRICS},
            "by_query_type": {},
            "by_subtype": {},
            "per_sample": [],
            "rows": 0,
            "failed_samples": 0,
        }

    mini_batch_size = max(
        1, int(os.getenv("RAGAS_MINI_BATCH_SIZE", str(max(4, batch_size))))
    )
    max_workers = max(1, int(os.getenv("RAGAS_MAX_WORKERS", "4")))
    batch_delay = float(os.getenv("RAGAS_BATCH_DELAY_SECONDS", "3.0"))

    cached = _load_cache(cache_path) if resume else {}
    pending_new: list[dict[str, Any]] = []
    pending_retry: list[dict[str, Any]] = []

    for prediction in predictions:
        sample_id = str(prediction["id"])
        scored = cached.get(sample_id)
        if scored is None:
            pending_new.append(prediction)
        elif not bool(scored.get("complete")):
            pending_retry.append(prediction)

    for prediction in pending_retry:
        sample_id = str(prediction["id"])
        max_retry = max(0, int(os.getenv("RAGAS_MAX_RETRY_ATTEMPTS", "2")))
        if max_retry == 0:
            continue
        updated = _evaluate_missing_metrics(
            prediction,
            cached.get(sample_id),
            llm=llm,
            embeddings=embeddings,
            max_attempts=max_retry,
        )
        _append_cache(cache_path, updated)
        cached[sample_id] = updated

    total_batches = (len(pending_new) + mini_batch_size - 1) // mini_batch_size
    for batch_idx, start in enumerate(
        range(0, len(pending_new), mini_batch_size), start=1
    ):
        batch = pending_new[start : start + mini_batch_size]
        ids = [str(item["id"]) for item in batch]
        print(
            f"[ragas] mini-batch {batch_idx}/{total_batches} ({len(batch)} samples: {ids[0]}..{ids[-1]})",
            flush=True,
        )
        records = _evaluate_mini_batch(
            batch, llm=llm, embeddings=embeddings, max_workers=max_workers
        )
        for record in records:
            _append_cache(cache_path, record)
            cached[str(record["id"])] = record
        if batch_idx < total_batches and batch_delay > 0:
            time.sleep(batch_delay)

    per_sample: list[dict[str, Any]] = [
        {
            **cached[str(prediction["id"])],
            "id": str(prediction["id"]),
            "query_type": prediction["query_type"],
            "subtype": prediction["subtype"],
        }
        for prediction in predictions
    ]

    def summarize(items: list[dict[str, Any]]) -> dict[str, float | int | None]:
        result: dict[str, float | int | None] = {
            metric: _aggregate([item.get(metric) for item in items])
            for metric in RAGAS_METRICS
        }
        result["failed_samples"] = sum(not bool(item.get("complete")) for item in items)
        result["valid_samples"] = len(items) - int(result["failed_samples"])
        return result

    def breakdown(field: str) -> dict[str, dict[str, float | int | None]]:
        grouped: dict[str, list[dict[str, Any]]] = {}
        for sample in per_sample:
            grouped.setdefault(str(sample[field]), []).append(sample)
        return {key: summarize(items) for key, items in sorted(grouped.items())}

    return {
        "overall": summarize(per_sample),
        "by_query_type": breakdown("query_type"),
        "by_subtype": breakdown("subtype"),
        "per_sample": per_sample,
        "rows": len(predictions),
        "failed_samples": sum(not bool(item.get("complete")) for item in per_sample),
    }


if __name__ == "__main__":
    sample = build_dataset(
        [
            {
                "question": "Điều A nói gì?",
                "answer": "A",
                "retrieved_contexts": ["Điều A"],
                "gold_contexts": ["Điều A"],
                "reference_answer": "A",
            }
        ]
    )
    assert len(sample.samples) == 1
    print("ragas adapter self-check: PASS")
