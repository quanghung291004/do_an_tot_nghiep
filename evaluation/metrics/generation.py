"""Deterministic generation metrics: ROUGE-L and BERTScore."""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

from rouge_score import rouge_scorer


class _UnicodeWordTokenizer:
    """Preserve Vietnamese diacritics when tokenizing text for ROUGE-L."""

    _TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)

    def tokenize(self, text: str) -> list[str]:
        return self._TOKEN_RE.findall(text.lower())


ROUGE = rouge_scorer.RougeScorer(
    ["rougeL"], use_stemmer=False, tokenizer=_UnicodeWordTokenizer()
)
DEFAULT_BERTSCORE_MODEL = "bert-base-multilingual-cased"


def rouge_l(answer: str, reference: str) -> float:
    if not answer or not reference:
        return 0.0
    return float(ROUGE.score(reference, answer)["rougeL"].fmeasure)


def bertscore_batch(
    answers: list[str],
    references: list[str],
    *,
    model_type: str = DEFAULT_BERTSCORE_MODEL,
    lang: str = "vi",
) -> list[float]:
    """Compute BERTScore F1; model download is intentionally lazy."""
    if len(answers) != len(references):
        raise ValueError("answers and references must have the same length")
    if not answers:
        return []
    from bert_score import score

    _, _, f1 = score(
        answers,
        references,
        model_type=model_type,
        lang=lang,
        verbose=False,
        rescale_with_baseline=False,
    )
    return [float(value) for value in f1]


def _average(items: list[dict[str, float]]) -> dict[str, float]:
    if not items:
        return {"sample_count": 0.0, "rouge_l": 0.0, "bertscore_f1": 0.0}
    return {
        "sample_count": float(len(items)),
        "rouge_l": sum(item["rouge_l"] for item in items) / len(items),
        "bertscore_f1": sum(item["bertscore_f1"] for item in items) / len(items),
    }


def _grouped(scored: list[dict[str, Any]], field: str) -> dict[str, dict[str, float]]:
    groups: dict[str, list[dict[str, float]]] = defaultdict(list)
    for item in scored:
        groups[str(item[field])].append(item)
    return {name: _average(items) for name, items in sorted(groups.items())}


def evaluate_generation_batch(
    predictions: list[dict[str, Any]],
    *,
    include_bertscore: bool = True,
    bertscore_model: str = DEFAULT_BERTSCORE_MODEL,
) -> dict[str, Any]:
    """Score predictions and return overall/type/subtype generation metrics."""
    answers = [str(item.get("answer", "")) for item in predictions]
    references = [str(item.get("reference_answer", "")) for item in predictions]
    bert_scores = (
        bertscore_batch(answers, references, model_type=bertscore_model)
        if include_bertscore
        else [0.0] * len(predictions)
    )
    scored: list[dict[str, Any]] = []
    for item, answer, reference, bert_value in zip(
        predictions, answers, references, bert_scores, strict=True
    ):
        scored.append(
            {
                **item,
                "rouge_l": rouge_l(answer, reference),
                "bertscore_f1": bert_value,
            }
        )
    return {
        "overall": _average(scored),
        "by_query_type": _grouped(scored, "query_type"),
        "by_subtype": _grouped(scored, "subtype"),
        "per_sample": [
            {
                "id": str(item["id"]),
                "rouge_l": item["rouge_l"],
                "bertscore_f1": item["bertscore_f1"],
            }
            for item in scored
        ],
    }


if __name__ == "__main__":
    assert rouge_l("câu trả lời", "câu trả lời") == 1.0
    result = evaluate_generation_batch([], include_bertscore=False)
    assert result["overall"]["sample_count"] == 0.0
    print("generation metrics self-check: PASS")
