"""Shared contracts for retrieval and generation experiment outputs."""

from __future__ import annotations

from typing import TypedDict


class RetrievalPrediction(TypedDict):
    id: str
    domain: str
    query_type: str
    subtype: str
    question: str
    retrieved_ids: list[str]
    retrieved_contexts: list[str]
    gold_ids: list[str]
    gold_contexts: list[str]
    reference_answer: str


class GenerationPrediction(RetrievalPrediction):
    answer: str


def prepare_sample_from_benchmark(
    row: dict, *, answer: str = ""
) -> GenerationPrediction:
    """Create an empty runner input compatible with all evaluation methods."""
    return {
        "id": str(row["id"]),
        "domain": str(row["domain"]),
        "query_type": str(row["query_type"]),
        "subtype": str(row["subtype"]),
        "question": str(row["question"]),
        "retrieved_ids": [],
        "retrieved_contexts": [],
        "gold_ids": list(row.get("gold_node_ids", [])),
        "gold_contexts": list(row.get("ground_truth_contexts", [])),
        "reference_answer": str(row.get("ground_truth_answer", "")),
        "answer": answer,
    }
