"""Dry-run infrastructure checks before launching the VH-RAG ablation study."""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

import yaml
from dotenv import load_dotenv
from qdrant_client import QdrantClient

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"
load_dotenv(BACKEND_ROOT / ".env")
sys.path.insert(0, str(PROJECT_ROOT))

from evaluation.metrics.generation import rouge_l  # noqa: E402
from evaluation.metrics.ragas_metrics import build_dataset  # noqa: E402
from evaluation.metrics.retrieval import evaluate_retrieval_batch  # noqa: E402

BENCHMARK = PROJECT_ROOT / "evaluation" / "datasets" / "benchmark.jsonl"
DB_PATH = BACKEND_ROOT / "data" / "vh_rag.db"
CONFIGS = (
    PROJECT_ROOT / "evaluation" / "configs" / "evaluation.yaml",
    PROJECT_ROOT / "evaluation" / "configs" / "experiment_matrix.yaml",
)
COLLECTIONS = (
    "kb_phap_luat",
    "kb_giao_duc",
    "kb_phap_luat_hierarchical",
    "kb_giao_duc_hierarchical",
)


def require(condition: bool, message: str, failures: list[str]) -> None:
    if condition:
        print(f"[PASS] {message}")
    else:
        print(f"[FAIL] {message}")
        failures.append(message)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Check VH-RAG evaluation prerequisites"
    )
    parser.add_argument(
        "--skip-runtime",
        action="store_true",
        help="Skip Qdrant connectivity checks for static environment validation",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    failures: list[str] = []
    require(BENCHMARK.exists(), "benchmark.jsonl exists", failures)
    rows = [
        json.loads(line)
        for line in BENCHMARK.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    require(len(rows) == 100, "benchmark contains 100 rows", failures)

    with sqlite3.connect(DB_PATH) as connection:
        node_count = int(
            connection.execute("SELECT COUNT(*) FROM document_nodes").fetchone()[0]
        )
    require(node_count >= 254, "SQLite contains hierarchical Parent Nodes", failures)

    if args.skip_runtime:
        print("[SKIP] Qdrant runtime checks (--skip-runtime)")
    else:
        client = QdrantClient(
            host=os.getenv("QDRANT_HOST", "localhost"),
            port=int(os.getenv("QDRANT_PORT", "6333")),
            api_key=os.getenv("QDRANT_API_KEY") or None,
        )
        try:
            try:
                collection_names = {
                    item.name for item in client.get_collections().collections
                }
            except Exception as exc:
                require(False, f"Qdrant is reachable: {exc}", failures)
                collection_names = set()
            for collection in COLLECTIONS:
                require(
                    collection in collection_names,
                    f"Qdrant collection exists: {collection}",
                    failures,
                )
        finally:
            client.close()

    for config_path in CONFIGS:
        require(config_path.exists(), f"config exists: {config_path.name}", failures)
        if config_path.exists():
            yaml.safe_load(config_path.read_text(encoding="utf-8"))
            print(f"[PASS] config parses: {config_path.name}")

    for domain in ("phap_luat", "giao_duc"):
        index_path = BACKEND_ROOT / "data" / "bm25_indices" / f"{domain}.pkl"
        require(index_path.exists(), f"BM25 index exists: {domain}", failures)

    sample = {
        "id": "self_check",
        "domain": "phap_luat",
        "query_type": "exact_lookup",
        "subtype": "standard",
        "question": "Câu hỏi kiểm tra",
        "retrieved_ids": ["node"],
        "retrieved_contexts": ["ngữ cảnh"],
        "gold_ids": ["node"],
        "gold_contexts": ["ngữ cảnh"],
        "reference_answer": "câu trả lời",
        "answer": "câu trả lời",
    }
    retrieval = evaluate_retrieval_batch([sample])
    require(
        retrieval["overall"]["hit_rate@1"] == 1.0,
        "retrieval metrics smoke test",
        failures,
    )
    require(
        rouge_l("câu trả lời", "câu trả lời") == 1.0, "ROUGE-L smoke test", failures
    )
    require(
        len(build_dataset([sample]).samples) == 1,
        "Ragas sample adapter smoke test",
        failures,
    )

    provider_ready = bool(os.getenv("OPENAI_API_KEY") or os.getenv("GEMINI_API_KEY"))
    status = (
        "configured"
        if provider_ready
        else "not configured; LLM judge will remain disabled"
    )
    print(f"[INFO] LLM-as-a-Judge provider: {status}")

    if failures:
        print(f"SETUP FAILED: {len(failures)} issue(s)")
        return 1
    print("EVALUATION SETUP READY")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
