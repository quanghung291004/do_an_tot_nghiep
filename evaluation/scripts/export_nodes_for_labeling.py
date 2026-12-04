"""Export clean hierarchical Parent Nodes as benchmark-labeling candidates."""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BENCHMARK_PATH = PROJECT_ROOT / "evaluation" / "datasets" / "benchmark.jsonl"
DB_PATH = PROJECT_ROOT / "backend" / "data" / "vh_rag.db"
OUTPUT_PATH = (
    PROJECT_ROOT / "evaluation" / "datasets" / "candidate_nodes_for_labeling.json"
)
CLEAN_TITLE = re.compile(r"^Điều\s+(\d+)[\.:]\s+")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export clean Parent Nodes for benchmark labeling"
    )
    parser.add_argument("--law-limit", type=int, default=45)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    return parser.parse_args()


def load_used_nodes(path: Path) -> set[str]:
    used: set[str] = set()
    if not path.exists():
        return used
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            row = json.loads(line)
            used.update(str(node_id) for node_id in row.get("gold_node_ids", []))
    return used


def article_number(title: str) -> int:
    match = CLEAN_TITLE.match(title)
    return int(match.group(1)) if match else 10**9


def load_nodes(path: Path, used: set[str]) -> list[dict[str, Any]]:
    with sqlite3.connect(path) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute("""
            SELECT n.node_id, d.domain, n.title, n.page_start, n.page_end, n.full_text
            FROM document_nodes n
            JOIN documents d ON d.id = n.document_id
            """).fetchall()
    nodes = []
    for row in rows:
        if not CLEAN_TITLE.match(str(row["title"])):
            continue
        nodes.append(
            {
                "node_id": row["node_id"],
                "domain": row["domain"],
                "title": row["title"],
                "page_start": row["page_start"],
                "page_end": row["page_end"],
                "already_used": row["node_id"] in used,
                "full_text": row["full_text"],
            }
        )
    return nodes


def sort_for_labeling(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        nodes,
        key=lambda item: (
            bool(item["already_used"]),
            article_number(str(item["title"])),
            str(item["node_id"]),
        ),
    )


def main() -> int:
    args = parse_args()
    used = load_used_nodes(BENCHMARK_PATH)
    nodes = load_nodes(DB_PATH, used)
    law_nodes = [
        node
        for node in nodes
        if node["domain"] == "phap_luat" and 250 <= len(node["full_text"]) <= 3000
    ]
    education_nodes = [node for node in nodes if node["domain"] == "giao_duc"]
    selected = sort_for_labeling(law_nodes)[: args.law_limit] + sort_for_labeling(
        education_nodes
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as handle:
        json.dump(selected, handle, ensure_ascii=False, indent=2)

    print(f"Exported {len(selected)} candidate nodes -> {args.output}")
    print(f"phap_luat: {min(len(law_nodes), args.law_limit)}/{len(law_nodes)} eligible")
    print(f"giao_duc: {len(education_nodes)} clean articles")
    print(f"already_used: {sum(bool(node['already_used']) for node in selected)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
