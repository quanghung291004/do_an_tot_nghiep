"""Validate the VH-RAG benchmark schema, references and target quotas."""

from __future__ import annotations

import argparse
import json
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BENCHMARK_PATH = PROJECT_ROOT / "evaluation" / "datasets" / "benchmark.jsonl"
DB_PATH = PROJECT_ROOT / "backend" / "data" / "vh_rag.db"
DOMAINS = {"phap_luat", "giao_duc"}
QUERY_TYPES = {
    "exact_lookup",
    "semantic",
    "multi_clause",
    "multi_intent",
    "false_premise",
    "unanswerable",
}
SUBTYPES = {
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
}
REQUIRED_FIELDS = {
    "id",
    "domain",
    "query_type",
    "subtype",
    "question",
    "gold_node_ids",
    "gold_pages",
    "ground_truth_contexts",
    "ground_truth_answer",
}
TARGET_TOTAL = 100
TARGET_PER_DOMAIN = 50
TARGET_QUOTA = {
    "exact_lookup": 18,
    "semantic": 24,
    "multi_clause": 22,
    "multi_intent": 14,
    "false_premise": 10,
    "unanswerable": 12,
}
RETRIEVAL_QUERY_TYPES = {"exact_lookup", "semantic", "multi_clause", "multi_intent"}


def load_benchmark(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    rows: list[dict[str, Any]] = []
    errors: list[str] = []
    try:
        with path.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    errors.append(f"line {line_number}: invalid JSON: {exc.msg}")
    except FileNotFoundError:
        errors.append(f"Benchmark not found: {path}")
    return rows, errors


def load_node_ids(path: Path) -> tuple[set[str], list[str]]:
    if not path.exists():
        return set(), [f"SQLite database not found: {path}"]
    try:
        with sqlite3.connect(path) as connection:
            rows = connection.execute("SELECT node_id FROM document_nodes").fetchall()
        return {str(row[0]) for row in rows}, []
    except sqlite3.Error as exc:
        return set(), [f"SQLite error: {exc}"]


def validate_rows(rows: list[dict[str, Any]], node_ids: set[str]) -> list[str]:
    errors: list[str] = []
    seen_ids: set[str] = set()
    seen_questions: set[str] = set()

    for index, row in enumerate(rows, start=1):
        label = f"row {index}"
        missing = sorted(REQUIRED_FIELDS - row.keys())
        if missing:
            errors.append(f"{label}: missing fields: {', '.join(missing)}")
            continue

        row_id = str(row["id"])
        question = str(row["question"]).strip()
        if not row_id:
            errors.append(f"{label}: id must be non-empty")
        if row_id in seen_ids:
            errors.append(f"{label}: duplicate id {row_id}")
        seen_ids.add(row_id)
        if not question:
            errors.append(f"{label}: question must be non-empty")
        if question in seen_questions:
            errors.append(f"{label}: duplicate question {question!r}")
        seen_questions.add(question)

        domain = row["domain"]
        query_type = row["query_type"]
        subtype = row["subtype"]
        if domain not in DOMAINS:
            errors.append(f"{label}: invalid domain {domain!r}")
        if query_type not in QUERY_TYPES:
            errors.append(f"{label}: invalid query_type {query_type!r}")
        if subtype not in SUBTYPES:
            errors.append(f"{label}: invalid subtype {subtype!r}")

        for list_field in ("gold_node_ids", "gold_pages", "ground_truth_contexts"):
            if not isinstance(row[list_field], list):
                errors.append(f"{label}: {list_field} must be a list")
        if not isinstance(row["ground_truth_answer"], str):
            errors.append(f"{label}: ground_truth_answer must be a string")

        gold_ids = (
            row["gold_node_ids"] if isinstance(row["gold_node_ids"], list) else []
        )
        if query_type in RETRIEVAL_QUERY_TYPES and not gold_ids:
            errors.append(f"{label}: {query_type} requires at least one gold_node_id")
        if query_type == "unanswerable" and gold_ids:
            errors.append(f"{label}: unanswerable requires gold_node_ids == []")
        if query_type == "false_premise" and subtype == "counterfactual" and gold_ids:
            errors.append(
                f"{label}: counterfactual false premise requires gold_node_ids == []"
            )
        for node_id in gold_ids:
            if node_id not in node_ids:
                errors.append(f"{label}: unknown gold_node_id {node_id}")

    return errors


def print_distribution(
    title: str, values: list[str], expected: set[str] | None = None
) -> None:
    counts = Counter(values)
    keys = sorted(expected | set(counts)) if expected is not None else sorted(counts)
    print(f"\n[{title}]")
    print(f"{'value':<28} count")
    print("-" * 40)
    for key in keys:
        print(f"{key:<28} {counts.get(key, 0)}")


def validate_targets(rows: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    if len(rows) < TARGET_TOTAL:
        errors.append(f"target total requires {TARGET_TOTAL} rows, found {len(rows)}")
    domains = Counter(str(row["domain"]) for row in rows)
    for domain in sorted(DOMAINS):
        if domains[domain] < TARGET_PER_DOMAIN:
            errors.append(
                f"target for {domain} requires {TARGET_PER_DOMAIN}, found {domains[domain]}"
            )
    types = Counter(str(row["query_type"]) for row in rows)
    for query_type, target in TARGET_QUOTA.items():
        if types[query_type] < target:
            errors.append(
                f"target for {query_type} requires {target}, found {types[query_type]}"
            )
    return errors


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate the VH-RAG benchmark")
    parser.add_argument("--strict-target", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    rows, errors = load_benchmark(BENCHMARK_PATH)
    node_ids, storage_errors = load_node_ids(DB_PATH)
    errors.extend(storage_errors)
    errors.extend(validate_rows(rows, node_ids))

    print(f"Benchmark: {BENCHMARK_PATH}")
    print(f"SQLite nodes: {len(node_ids)}")
    print_distribution("Domain", [str(row.get("domain")) for row in rows], DOMAINS)
    print_distribution(
        "Query type", [str(row.get("query_type")) for row in rows], QUERY_TYPES
    )
    print_distribution("Subtype", [str(row.get("subtype")) for row in rows], SUBTYPES)
    print(f"\nProgress: {len(rows)}/{TARGET_TOTAL} ({len(rows) / TARGET_TOTAL:.1%})")
    types = Counter(str(row.get("query_type")) for row in rows)
    print("\n[Target quota]")
    for query_type, target in TARGET_QUOTA.items():
        print(f"{query_type:<20} {types[query_type]:>3}/{target}")

    if args.strict_target:
        errors.extend(validate_targets(rows))
    if errors:
        print("\nVALIDATION ERRORS")
        for error in errors:
            print(f"- {error}")
        return 1
    print("\nVALIDATION PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
