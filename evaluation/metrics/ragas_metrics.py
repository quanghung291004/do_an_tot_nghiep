"""Ragas LLM-as-a-Judge adapter for VH-RAG experiment predictions."""

from __future__ import annotations

import warnings
from typing import Any

from ragas import EvaluationDataset, SingleTurnSample, evaluate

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
    """Map ablation outputs to Ragas' canonical single-turn schema."""
    samples = [
        SingleTurnSample(
            user_input=str(item["question"]),
            response=str(item.get("answer", "")),
            retrieved_contexts=[
                str(value) for value in item.get("retrieved_contexts", [])
            ],
            reference_contexts=[str(value) for value in item.get("gold_contexts", [])],
            reference=str(item.get("reference_answer", "")),
        )
        for item in predictions
    ]
    return EvaluationDataset(samples=samples)


def evaluate_ragas_batch(
    predictions: list[dict[str, Any]],
    *,
    llm: Any,
    embeddings: Any | None = None,
    batch_size: int = 4,
    show_progress: bool = True,
) -> dict[str, Any]:
    """Run the four LLM-as-a-Judge metrics and return serializable results."""
    if not predictions:
        return {
            "overall": {name: 0.0 for name in RAGAS_METRICS},
            "per_sample": [],
            "rows": 0,
        }
    metrics = [
        Faithfulness(),
        ResponseRelevancy(),
        LLMContextPrecisionWithReference(),
        LLMContextRecall(),
    ]
    result = evaluate(
        dataset=build_dataset(predictions),
        metrics=metrics,
        llm=llm,
        embeddings=embeddings,
        batch_size=batch_size,
        show_progress=show_progress,
        raise_exceptions=False,
    )
    frame = result.to_pandas()
    normalized = frame.fillna(0.0)
    per_sample = normalized.to_dict(orient="records")
    for prediction, sample in zip(predictions, per_sample, strict=True):
        sample["id"] = prediction["id"]
        sample["query_type"] = prediction["query_type"]
        sample["subtype"] = prediction["subtype"]
    overall = {
        name: float(normalized[name].mean()) if name in normalized else 0.0
        for name in RAGAS_METRICS
    }

    def breakdown(field: str) -> dict[str, dict[str, float]]:
        grouped: dict[str, list[dict[str, Any]]] = {}
        for sample in per_sample:
            grouped.setdefault(str(sample.get(field, "unknown")), []).append(sample)
        return {
            key: {
                metric: sum(float(row.get(metric, 0.0) or 0.0) for row in items)
                / len(items)
                for metric in RAGAS_METRICS
            }
            for key, items in sorted(grouped.items())
        }

    return {
        "overall": overall,
        "by_query_type": breakdown("query_type"),
        "by_subtype": breakdown("subtype"),
        "per_sample": per_sample,
        "rows": len(predictions),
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
