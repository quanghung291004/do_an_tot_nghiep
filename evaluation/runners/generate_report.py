"""Generate Chapter 4 ablation tables and 300-DPI comparison figures."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import pandas as pd

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.titlesize": 13,
        "axes.labelsize": 11,
    }
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = PROJECT_ROOT / "evaluation" / "results"
SUMMARY_COLUMNS = (
    "hit_rate@1",
    "hit_rate@3",
    "hit_rate@5",
    "mrr",
    "ndcg@5",
    "rouge_l",
    "bertscore_f1",
    "faithfulness",
    "answer_relevancy",
    "llm_context_precision_with_reference",
    "context_recall",
)
RAGAS_COLUMNS = SUMMARY_COLUMNS[-4:]
QUERY_TYPES = (
    "exact_lookup",
    "semantic",
    "multi_clause",
    "multi_intent",
    "false_premise",
    "unanswerable",
)
CONFIG_ORDER = ("naive_rag", "hybrid_rag", "vh_rag")


def ragas_score(container: dict[str, Any], key: str) -> float:
    value = container.get(key)
    return float("nan") if value is None else float(value)


def load_metrics() -> list[dict[str, Any]]:
    documents = [
        json.loads(path.read_text(encoding="utf-8"))
        for path in RESULTS_DIR.glob("metrics_*.json")
    ]
    if not documents:
        raise ValueError(f"No metrics_*.json files found in {RESULTS_DIR}")
    order = {config_id: index for index, config_id in enumerate(CONFIG_ORDER)}
    return sorted(documents, key=lambda item: order.get(item["config_id"], len(order)))


def overall_rows(documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for document in documents:
        metrics = document["metrics"]
        retrieval = metrics["retrieval"]["overall"]
        generation = metrics["generation"]["overall"]
        ragas = metrics.get("ragas", {}).get("overall", {})
        rows.append(
            {
                "config_id": document["config_id"],
                "samples": document["prediction_count"],
                **{key: float(retrieval.get(key, 0.0)) for key in SUMMARY_COLUMNS[:5]},
                **{
                    key: float(generation.get(key, 0.0))
                    for key in ("rouge_l", "bertscore_f1")
                },
                **{key: ragas_score(ragas, key) for key in RAGAS_COLUMNS},
            }
        )
    return rows


def query_type_rows(documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for document in documents:
        metrics = document["metrics"]
        retrieval = metrics["retrieval"]["by_query_type"]
        generation = metrics["generation"]["by_query_type"]
        ragas = metrics.get("ragas", {}).get("by_query_type", {})
        for query_type in QUERY_TYPES:
            row: dict[str, Any] = {
                "config_id": document["config_id"],
                "query_type": query_type,
            }
            retrieval_group = retrieval.get(query_type, {})
            generation_group = generation.get(query_type, {})
            ragas_group = ragas.get(query_type, {})
            row.update(
                {
                    key: float(retrieval_group.get(key, 0.0))
                    for key in SUMMARY_COLUMNS[:5]
                }
            )
            row.update(
                {
                    key: float(generation_group.get(key, 0.0))
                    for key in ("rouge_l", "bertscore_f1")
                }
            )
            row.update({key: ragas_score(ragas_group, key) for key in RAGAS_COLUMNS})
            rows.append(row)
    return rows


def grouped_bars(
    frame: pd.DataFrame,
    metrics: list[str],
    title: str,
    output_path: Path,
) -> None:
    configurations = frame["config_id"].tolist()
    width = 0.8 / len(configurations)
    positions = range(len(metrics))
    figure, axis = plt.subplots(figsize=(12, 6))
    for index, configuration in enumerate(configurations):
        row = frame[frame["config_id"] == configuration].iloc[0]
        axis.bar(
            [position + index * width for position in positions],
            [row[metric] for metric in metrics],
            width,
            label=configuration,
        )
    axis.set_xticks(
        [position + width for position in positions], metrics, rotation=20, ha="right"
    )
    axis.set_ylim(0, 1)
    axis.set_ylabel("Score")
    axis.set_title(title)
    axis.grid(axis="y", alpha=0.25)
    axis.legend()
    figure.tight_layout()
    figure.savefig(output_path, dpi=300)
    plt.close(figure)


def generate_query_type_chart(frame: pd.DataFrame, output_path: Path) -> None:
    configurations = [
        config_id for config_id in CONFIG_ORDER if config_id in set(frame["config_id"])
    ]
    width = 0.8 / len(configurations)
    positions = range(len(QUERY_TYPES))
    figure, axis = plt.subplots(figsize=(13, 6))
    for index, configuration in enumerate(configurations):
        subset = (
            frame[frame["config_id"] == configuration]
            .set_index("query_type")
            .reindex(QUERY_TYPES)
        )
        axis.bar(
            [position + index * width for position in positions],
            subset["rouge_l"].fillna(0.0),
            width,
            label=configuration,
        )
    axis.set_xticks(
        [position + width for position in positions],
        QUERY_TYPES,
        rotation=25,
        ha="right",
    )
    axis.set_ylim(0, 1)
    axis.set_ylabel("ROUGE-L")
    axis.set_title("Hiệu năng Generation theo 6 kiểu truy vấn")
    axis.grid(axis="y", alpha=0.25)
    axis.legend()
    figure.tight_layout()
    figure.savefig(output_path, dpi=300)
    plt.close(figure)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate VH-RAG ablation report")
    parser.parse_args()
    documents = load_metrics()
    summary = pd.DataFrame(overall_rows(documents))
    by_query_type = pd.DataFrame(query_type_rows(documents))
    summary.to_csv(RESULTS_DIR / "ablation_summary.csv", index=False)
    by_query_type.to_csv(RESULTS_DIR / "ablation_by_query_type.csv", index=False)
    markdown = summary.to_markdown(index=False, floatfmt=".4f")
    (RESULTS_DIR / "ablation_summary.md").write_text(
        "# Ablation Study - VH-RAG\n\n" + markdown + "\n",
        encoding="utf-8",
    )

    grouped_bars(
        summary,
        ["hit_rate@1", "hit_rate@5", "mrr", "ndcg@5"],
        "So sánh hiệu năng Retrieval",
        RESULTS_DIR / "fig_retrieval_comparison.png",
    )
    grouped_bars(
        summary,
        ["rouge_l", "bertscore_f1", *RAGAS_COLUMNS],
        "So sánh Generation và Ragas",
        RESULTS_DIR / "fig_generation_ragas.png",
    )
    generate_query_type_chart(
        by_query_type,
        RESULTS_DIR / "fig_query_type_breakdown.png",
    )
    print(
        f"Generated ablation report from {len(documents)} configurations in {RESULTS_DIR}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
