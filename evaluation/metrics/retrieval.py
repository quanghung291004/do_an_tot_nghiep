"""Pure-Python retrieval metrics with query type and subtype breakdowns."""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any, Iterable

K_VALUES = (1, 3, 5)
QUERY_TYPES = (
    "exact_lookup",
    "semantic",
    "multi_clause",
    "multi_intent",
    "false_premise",
    "unanswerable",
)
SUBTYPES = (
    "standard",
    "informal_slang",
    "comparison",
    "conditional_exception",
    "multi_hop",
    "unrelated_compound",
    "partial_answerable",
    "mismatched_reference",
    "counterfactual",
    "out_of_database",
    "cross_domain",
    "missing_detail",
    "underspecified",
    "temporal_conflict",
    "aggregation_trap",
    "prompt_injection",
)


def _deduplicate(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    unique: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            unique.append(value)
    return unique


def hit_rate_at_k(retrieved_ids: list[str], gold_ids: list[str], k: int) -> float:
    """Return 1 when at least one gold identifier appears in the top-k."""
    if k <= 0 or not gold_ids:
        return 0.0
    return float(bool(set(_deduplicate(retrieved_ids)[:k]) & set(gold_ids)))


def reciprocal_rank(retrieved_ids: list[str], gold_ids: list[str]) -> float:
    """Return reciprocal rank of the first relevant identifier."""
    gold = set(gold_ids)
    for rank, retrieved_id in enumerate(_deduplicate(retrieved_ids), start=1):
        if retrieved_id in gold:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(retrieved_ids: list[str], gold_ids: list[str], k: int) -> float:
    """Compute binary NDCG@K over a deduplicated result list."""
    if k <= 0 or not gold_ids:
        return 0.0
    retrieved = _deduplicate(retrieved_ids)[:k]
    gold = set(gold_ids)
    dcg = sum(
        1.0 / math.log2(rank + 1)
        for rank, item in enumerate(retrieved, start=1)
        if item in gold
    )
    ideal_relevant = min(len(gold), k)
    idcg = sum(1.0 / math.log2(rank + 1) for rank in range(1, ideal_relevant + 1))
    return dcg / idcg if idcg else 0.0


def _metric_group(
    predictions: list[dict[str, Any]], k_values: tuple[int, ...]
) -> dict[str, Any]:
    eligible = [item for item in predictions if item.get("gold_ids")]
    non_retrieval_samples = len(predictions) - len(eligible)
    result: dict[str, Any] = {
        "sample_count": len(eligible),
        "non_retrieval_samples": non_retrieval_samples,
        "mrr": (
            sum(
                reciprocal_rank(item.get("retrieved_ids", []), item.get("gold_ids", []))
                for item in eligible
            )
            / len(eligible)
            if eligible
            else 0.0
        ),
    }
    for k in k_values:
        result[f"hit_rate@{k}"] = (
            sum(
                hit_rate_at_k(
                    item.get("retrieved_ids", []), item.get("gold_ids", []), k
                )
                for item in eligible
            )
            / len(eligible)
            if eligible
            else 0.0
        )
        result[f"ndcg@{k}"] = (
            sum(
                ndcg_at_k(item.get("retrieved_ids", []), item.get("gold_ids", []), k)
                for item in eligible
            )
            / len(eligible)
            if eligible
            else 0.0
        )
    return result


def _breakdown(
    predictions: list[dict[str, Any]],
    field: str,
    k_values: tuple[int, ...],
    expected_names: tuple[str, ...],
) -> dict[str, dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for prediction in predictions:
        groups[str(prediction.get(field, "unknown"))].append(prediction)
    names = dict.fromkeys((*expected_names, *sorted(groups)))
    return {name: _metric_group(groups.get(name, []), k_values) for name in names}


def evaluate_retrieval_batch(
    predictions: list[dict[str, Any]], k_values: tuple[int, ...] = K_VALUES
) -> dict[str, Any]:
    """Evaluate retrieval predictions and report overall/type/subtype metrics."""
    if not k_values or any(k <= 0 for k in k_values):
        raise ValueError("k_values must contain only positive integers")
    return {
        "overall": _metric_group(predictions, k_values),
        "by_query_type": _breakdown(predictions, "query_type", k_values, QUERY_TYPES),
        "by_subtype": _breakdown(predictions, "subtype", k_values, SUBTYPES),
    }


if __name__ == "__main__":
    assert hit_rate_at_k(["x", "x", "gold"], ["gold"], 1) == 0.0
    assert hit_rate_at_k(["x", "x", "gold"], ["gold"], 2) == 1.0
    assert reciprocal_rank(["x", "gold", "gold"], ["gold"]) == 0.5
    assert ndcg_at_k(["gold"], ["gold"], 3) == 1.0
    assert math.isclose(ndcg_at_k(["x", "gold"], ["gold"], 3), 1 / math.log2(3))

    result = evaluate_retrieval_batch(
        [
            {
                "retrieved_ids": ["a"],
                "gold_ids": ["a"],
                "query_type": "exact_lookup",
                "subtype": "standard",
            },
            {
                "retrieved_ids": ["b"],
                "gold_ids": [],
                "query_type": "unanswerable",
                "subtype": "out_of_database",
            },
        ]
    )
    assert result["overall"]["sample_count"] == 1
    assert result["overall"]["non_retrieval_samples"] == 1
    assert result["overall"]["hit_rate@1"] == 1.0
    assert set(result["by_query_type"]) == set(QUERY_TYPES)
    assert set(result["by_subtype"]) == set(SUBTYPES)
    print("retrieval metrics self-check: PASS")
