"""End-to-end VH-RAG generation smoke test for four safety/coverage cases."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from qdrant_client import QdrantClient

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_ROOT))
load_dotenv(BACKEND_ROOT / ".env")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from app.db.sqlite_manager import SQLiteManager  # noqa: E402
from app.generation.generator import RAGGenerator, REFUSAL_ANSWER  # noqa: E402
from app.generation.pipeline import RAGPipeline  # noqa: E402
from app.retrieval.embeddings import EmbeddingService  # noqa: E402

TEST_CASES = (
    (
        "phap_luat",
        "standard",
        "Thời giờ làm việc bình thường của người lao động được quy định như thế nào?",
    ),
    (
        "giao_duc",
        "standard",
        "Sinh viên bị cảnh báo học tập trong những trường hợp nào?",
    ),
    (
        "phap_luat",
        "false_premise",
        "Điều 100 có phải quy định thời giờ làm việc bình thường hay không?",
    ),
    (
        "phap_luat",
        "unanswerable",
        "Mức phạt vượt đèn đỏ khi điều khiển xe máy hiện nay là bao nhiêu?",
    ),
)


def main() -> int:
    client = QdrantClient(
        host=os.getenv("QDRANT_HOST", "localhost"),
        port=int(os.getenv("QDRANT_PORT", "6333")),
        api_key=os.getenv("QDRANT_API_KEY") or None,
    )
    try:
        pipeline = RAGPipeline(
            client=client,
            db=SQLiteManager(),
            embedder=EmbeddingService(),
            generator=RAGGenerator(),
        )
        configuration = {
            "sparse": True,
            "hierarchical": True,
            "rerank": True,
            "final_top_k": 5,
            "dense_top_candidates": 20,
        }
        for index, (domain, scenario, query) in enumerate(TEST_CASES):
            print("\n" + "=" * 100)
            print(f"[{scenario}] [{domain}] {query}")
            result = pipeline.run(query, domain, configuration)
            print("\nTop-k retrieved:")
            for rank, item in enumerate(result["retrieved"], start=1):
                print(
                    f"  [{rank}] score={item.get('rerank_score', item.get('rrf_score', 0.0)):.4f} "
                    f"page={item.get('page_number')} parent_id={item.get('parent_id')}"
                )
            print(f"\nAnswer:\n{result['answer']}")
            print(f"Refused: {result['refused']}")
            print(f"Citations: {result['citations']}")
            if scenario == "unanswerable":
                assert result["answer"] == REFUSAL_ANSWER
                assert result["refused"] is True
                assert result["citations"] == []
            else:
                assert result["refused"] is False
            if index < len(TEST_CASES) - 1:
                time.sleep(3.0)
        return 0
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
