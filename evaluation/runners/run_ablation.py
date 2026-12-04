"""Run reproducible Naive/Hybrid/VH-RAG ablation experiments."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_google_genai import ChatGoogleGenerativeAI
from qdrant_client import QdrantClient
from ragas.embeddings import LangchainEmbeddingsWrapper
from ragas.llms import LangchainLLMWrapper

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(BACKEND_ROOT))
load_dotenv(BACKEND_ROOT / ".env")

from app.db.sqlite_manager import SQLiteManager  # noqa: E402
from app.generation.generator import RAGGenerator  # noqa: E402
from app.generation.pipeline import RAGPipeline  # noqa: E402
from app.retrieval.embeddings import EmbeddingService  # noqa: E402
from evaluation.metrics.generation import evaluate_generation_batch  # noqa: E402
from evaluation.metrics.ragas_metrics import evaluate_ragas_batch  # noqa: E402
from evaluation.metrics.retrieval import evaluate_retrieval_batch  # noqa: E402

EXPERIMENT_CONFIG = PROJECT_ROOT / "evaluation" / "configs" / "experiment_matrix.yaml"
EVALUATION_CONFIG = PROJECT_ROOT / "evaluation" / "configs" / "evaluation.yaml"
BENCHMARK_PATH = PROJECT_ROOT / "evaluation" / "datasets" / "benchmark.jsonl"
RESULTS_DIR = PROJECT_ROOT / "evaluation" / "results"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run VH-RAG ablation study")
    parser.add_argument(
        "--configs",
        nargs="+",
        choices=("naive_rag", "hybrid_rag", "vh_rag"),
        default=list(("naive_rag", "hybrid_rag", "vh_rag")),
    )
    parser.add_argument("--limit", type=int)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--delay-seconds", type=float, default=3.0)
    parser.add_argument("--skip-bertscore", action="store_true")
    parser.add_argument("--skip-ragas", action="store_true")
    return parser.parse_args()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def write_jsonl(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def representative_limit(
    rows: list[dict[str, Any]], limit: int | None
) -> list[dict[str, Any]]:
    if limit is None:
        return rows
    if limit == 6:
        selected: list[dict[str, Any]] = []
        for query_type in (
            "exact_lookup",
            "semantic",
            "multi_clause",
            "multi_intent",
            "false_premise",
            "unanswerable",
        ):
            match = next((row for row in rows if row["query_type"] == query_type), None)
            if match:
                selected.append(match)
        return selected
    return rows[:limit]


def create_judge_objects() -> tuple[Any, Any]:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is required unless --skip-ragas is used")
    llm = ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        google_api_key=api_key,
        temperature=0,
        max_retries=6,
    )
    embeddings = HuggingFaceEmbeddings(
        model_name="BAAI/bge-m3",
        model_kwargs={"local_files_only": True},
        encode_kwargs={"normalize_embeddings": True},
    )
    return LangchainLLMWrapper(llm), LangchainEmbeddingsWrapper(embeddings)


def build_prediction(
    row: dict[str, Any], config_id: str, result: dict[str, Any]
) -> dict[str, Any]:
    return {
        "id": row["id"],
        "config_id": config_id,
        "domain": row["domain"],
        "query_type": row["query_type"],
        "subtype": row["subtype"],
        "question": row["question"],
        "retrieved_ids": result["retrieved_ids"],
        "retrieved_contexts": result["retrieved_contexts"],
        "gold_ids": row["gold_node_ids"],
        "gold_contexts": row["ground_truth_contexts"],
        "reference_answer": row["ground_truth_answer"],
        "answer": result["answer"],
        "citations": result["citations"],
        "refused": result["refused"],
        "retrieved": result["retrieved"],
    }


def evaluate_predictions(
    predictions: list[dict[str, Any]],
    evaluation_config: dict[str, Any],
    *,
    skip_bertscore: bool,
    skip_ragas: bool,
) -> dict[str, Any]:
    retrieval = evaluate_retrieval_batch(
        predictions,
        tuple(evaluation_config["deterministic"]["retrieval"]["k_values"]),
    )
    generation_config = evaluation_config["deterministic"]["generation"]
    generation = evaluate_generation_batch(
        predictions,
        include_bertscore=not skip_bertscore
        and bool(generation_config.get("bertscore_f1", True)),
        bertscore_model=generation_config.get(
            "bertscore_model", "bert-base-multilingual-cased"
        ),
    )
    ragas_result: dict[str, Any] = {"skipped": True}
    if not skip_ragas:
        llm, embeddings = create_judge_objects()
        ragas_result = evaluate_ragas_batch(
            predictions,
            llm=llm,
            embeddings=embeddings,
            batch_size=int(evaluation_config["llm_as_judge"].get("batch_size", 4)),
        )
    return {"retrieval": retrieval, "generation": generation, "ragas": ragas_result}


def main() -> int:
    args = parse_args()
    experiment_config = yaml.safe_load(EXPERIMENT_CONFIG.read_text(encoding="utf-8"))
    evaluation_config = yaml.safe_load(EVALUATION_CONFIG.read_text(encoding="utf-8"))
    benchmark = representative_limit(load_jsonl(BENCHMARK_PATH), args.limit)
    config_by_id = {
        str(item["id"]): item for item in experiment_config["configurations"]
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    client = QdrantClient(
        host=os.getenv("QDRANT_HOST", "localhost"),
        port=int(os.getenv("QDRANT_PORT", "6333")),
        api_key=os.getenv("QDRANT_API_KEY") or None,
    )
    try:
        generator = RAGGenerator()
        pipeline = RAGPipeline(
            client=client,
            db=SQLiteManager(),
            embedder=EmbeddingService(),
            generator=generator,
        )
        for config_id in args.configs:
            config = {
                **config_by_id[config_id],
                "final_top_k": experiment_config["retrieval"]["final_top_k"],
                "dense_top_candidates": experiment_config["retrieval"][
                    "dense_top_candidates"
                ],
            }
            prediction_path = RESULTS_DIR / f"predictions_{config_id}.jsonl"
            existing = load_jsonl(prediction_path) if args.resume else []
            existing_ids = {str(row["id"]) for row in existing}
            if not args.resume and prediction_path.exists():
                prediction_path.unlink()
            for index, row in enumerate(benchmark, start=1):
                if str(row["id"]) in existing_ids:
                    print(f"[{config_id}] skip {row['id']} (resume)")
                    continue
                print(f"[{config_id}] {index}/{len(benchmark)} {row['id']}")
                output = pipeline.run(row["question"], row["domain"], config)
                prediction = build_prediction(row, config_id, output)
                write_jsonl(prediction_path, prediction)
                existing.append(prediction)
                if args.delay_seconds > 0 and index < len(benchmark):
                    time.sleep(args.delay_seconds)

            metrics = evaluate_predictions(
                existing,
                evaluation_config,
                skip_bertscore=args.skip_bertscore,
                skip_ragas=args.skip_ragas,
            )
            metrics_document = {
                "config_id": config_id,
                "prediction_count": len(existing),
                "config": config,
                "metrics": metrics,
            }
            metrics_path = RESULTS_DIR / f"metrics_{config_id}.json"
            metrics_path.write_text(
                json.dumps(metrics_document, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            print(f"Saved {metrics_path}")
        return 0
    except Exception as exc:
        print(f"ERROR: ablation run failed: {exc}", file=sys.stderr)
        return 1
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
