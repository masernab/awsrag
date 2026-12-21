"""Gradio UI to run the retrieval and answer evaluations separately and chart the results.

Launch with:
    uv run python -m my_aws_rag.eval_app
"""

import tempfile
import typing

import gradio as gr
import pandas as pd
import plotly.graph_objects as go

from my_aws_rag.config import get_settings
from my_aws_rag.evaluation import evaluate_answer, evaluate_retrieval
from my_aws_rag.retrieve import load_retriever
from my_aws_rag.testset import Category, TestQuestion, load_tests

CATEGORIES: list[str] = list(typing.get_args(Category))
RETRIEVAL_METRICS = ["mrr", "ndcg", "keyword_coverage"]
ANSWER_METRICS = ["accuracy", "completeness", "relevance"]


def filter_tests(categories: list[str], limit: float | None) -> list[TestQuestion]:
    """Return the test questions in the selected categories, capped at limit (0 = all)."""
    tests = [t for t in load_tests() if t.category in (categories or CATEGORIES)]
    limit = int(limit or 0)
    return tests[:limit] if limit > 0 else tests


def by_category(df: pd.DataFrame, metrics: list[str]) -> pd.DataFrame:
    """Average the metrics per category and append an ALL row."""
    grouped = df.groupby("category")[metrics].mean()
    grouped.loc["ALL"] = df[metrics].mean()
    return grouped


def grouped_bar(summary: pd.DataFrame, title: str, y_range: list[float]) -> go.Figure:
    """Grouped bar chart with one group per category and one bar per metric."""
    fig = go.Figure(
        [go.Bar(name=metric, x=summary.index, y=summary[metric]) for metric in summary.columns]
    )
    fig.update_layout(
        title=title, barmode="group", yaxis_range=y_range, legend_title_text="Metric"
    )
    return fig


def write_csv(df: pd.DataFrame, prefix: str) -> str:
    """Write the per-question table to a temporary CSV file and return its path."""
    with tempfile.NamedTemporaryFile(
        "w", suffix=".csv", prefix=prefix, delete=False, encoding="utf-8", newline=""
    ) as file:
        df.to_csv(file, index=False)
        return file.name


# --- Retrieval ---------------------------------------------------------------


def retrieval_results(tests: list[TestQuestion], k: int, progress: gr.Progress) -> pd.DataFrame:
    """Run the retrieval evaluation and return one row per question."""
    retriever = load_retriever(k=int(k))
    rows = []
    for test in progress.tqdm(tests, desc="Evaluating retrieval"):
        result = evaluate_retrieval(test, retriever)
        rows.append(
            {
                "category": test.category,
                "question": test.question,
                "mrr": round(result.mrr, 3),
                "ndcg": round(result.ndcg, 3),
                "keywords_found": result.keywords_found,
                "total_keywords": result.total_keywords,
                "keyword_coverage": round(result.keyword_coverage, 3),
            }
        )
    return pd.DataFrame(rows)


def retrieval_figures(df: pd.DataFrame) -> tuple[go.Figure, go.Figure]:
    """Per-category metrics chart and per-question MRR distribution."""
    bars = grouped_bar(
        by_category(df, RETRIEVAL_METRICS), "Retrieval metrics by category", [0, 1.05]
    )
    spread = go.Figure(
        [
            go.Box(y=df.loc[df["category"] == category, "mrr"], name=category, boxpoints="all")
            for category in sorted(df["category"].unique())
        ]
    )
    spread.update_layout(
        title="Per-question MRR by category", yaxis_range=[-0.05, 1.05], showlegend=False
    )
    return bars, spread


def run_retrieval(categories, limit, k, progress=gr.Progress()):
    tests = filter_tests(categories, limit)
    if not tests:
        raise gr.Error("No test questions match the selected filters.")

    df = retrieval_results(tests, k, progress)
    bars, spread = retrieval_figures(df)
    summary = (
        f"### Overall (n={len(df)}, k={int(k)})\n"
        f"**MRR:** {df['mrr'].mean():.3f} &nbsp;·&nbsp; "
        f"**nDCG:** {df['ndcg'].mean():.3f} &nbsp;·&nbsp; "
        f"**Keyword coverage:** {df['keyword_coverage'].mean():.1%}"
    )
    return summary, bars, spread, df, write_csv(df, "retrieval_eval_")


# --- Answers -----------------------------------------------------------------


def answer_results(tests: list[TestQuestion], progress: gr.Progress) -> pd.DataFrame:
    """Generate and grade an answer for each question; return one row per question.

    A question whose generation or grading fails gets empty scores and the error
    as feedback, so one failure does not abort the whole run.
    """
    from my_aws_rag.answer import answer_question

    rows = []
    for test in progress.tqdm(tests, desc="Evaluating answers"):
        row = {"category": test.category, "question": test.question, "answer": ""}
        try:
            row["answer"], _ = answer_question(test.question)
            grade = evaluate_answer(test, generated_answer=row["answer"])
            row |= {m: getattr(grade, m) for m in ANSWER_METRICS}
            row["feedback"] = grade.feedback
        except Exception as error:  # noqa: BLE001 - recorded in the table instead
            row |= {m: None for m in ANSWER_METRICS}
            row["feedback"] = f"ERROR: {error}"
        rows.append(row)
    return pd.DataFrame(rows, columns=["category", "question", "answer", *ANSWER_METRICS, "feedback"])


def answer_figures(df: pd.DataFrame) -> tuple[go.Figure, go.Figure]:
    """Per-category scores chart and distribution of 1-5 scores per criterion."""
    bars = grouped_bar(by_category(df, ANSWER_METRICS), "Judge scores by category", [0, 5.2])
    distribution = go.Figure(
        [
            go.Bar(
                name=str(score),
                x=ANSWER_METRICS,
                y=[(df[m] == score).sum() for m in ANSWER_METRICS],
            )
            for score in range(1, 6)
        ]
    )
    distribution.update_layout(
        title="Score distribution",
        barmode="stack",
        yaxis_title="Questions",
        legend_title_text="Score",
    )
    return bars, distribution


def run_answers(categories, limit, progress=gr.Progress()):
    tests = filter_tests(categories, limit)
    if not tests:
        raise gr.Error("No test questions match the selected filters.")

    df = answer_results(tests, progress)
    graded = df.dropna(subset=ANSWER_METRICS)
    if graded.empty:
        raise gr.Error(f"Every question failed. First error: {df['feedback'].iloc[0]}")

    bars, distribution = answer_figures(graded)
    failed = len(df) - len(graded)
    summary = (
        f"### Overall (n={len(graded)}{f', {failed} failed' if failed else ''})\n"
        f"**Accuracy:** {graded['accuracy'].mean():.2f}/5 &nbsp;·&nbsp; "
        f"**Completeness:** {graded['completeness'].mean():.2f}/5 &nbsp;·&nbsp; "
        f"**Relevance:** {graded['relevance'].mean():.2f}/5"
    )
    return summary, bars, distribution, df, write_csv(df, "answer_eval_")


# --- UI ----------------------------------------------------------------------


def build_app() -> gr.Blocks:
    settings = get_settings()
    with gr.Blocks(title="AWS RAG Evaluation") as demo:
        gr.Markdown(
            "# AWS RAG Evaluation\n"
            f"Embeddings: `{settings.embedding_provider}:{settings.embedding_model}` · "
            f"Reranker: `{settings.reranker_model}` · "
            f"LLM: `{settings.llm_provider}:{settings.llm_model}`"
        )
        with gr.Row():
            categories = gr.CheckboxGroup(
                CATEGORIES, value=CATEGORIES, label="Categories", scale=4
            )
            limit = gr.Number(
                value=0, minimum=0, precision=0, label="Max questions (0 = all)", scale=1
            )

        with gr.Tab("Retrieval"):
            with gr.Row():
                k = gr.Slider(
                    1, 20, value=settings.retrieval_k, step=1, label="k (chunks retrieved)"
                )
                run_retrieval_button = gr.Button("Run retrieval evaluation", variant="primary")
            retrieval_summary = gr.Markdown()
            with gr.Row():
                retrieval_bars = gr.Plot()
                retrieval_spread = gr.Plot()
            retrieval_table = gr.Dataframe(label="Per-question results", wrap=True)
            retrieval_csv = gr.File(label="Download CSV")

        with gr.Tab("Answers (LLM judge)"):
            gr.Markdown(
                "Each question makes **two LLM calls** (RAG answer + judge). "
                "Use *Max questions* to try a small sample first."
            )
            run_answers_button = gr.Button("Run answer evaluation", variant="primary")
            answer_summary = gr.Markdown()
            with gr.Row():
                answer_bars = gr.Plot()
                answer_distribution = gr.Plot()
            answer_table = gr.Dataframe(label="Per-question results", wrap=True)
            answer_csv = gr.File(label="Download CSV")

        run_retrieval_button.click(
            run_retrieval,
            inputs=[categories, limit, k],
            outputs=[retrieval_summary, retrieval_bars, retrieval_spread, retrieval_table, retrieval_csv],
        )
        run_answers_button.click(
            run_answers,
            inputs=[categories, limit],
            outputs=[answer_summary, answer_bars, answer_distribution, answer_table, answer_csv],
        )

    return demo


def main():
    build_app().launch(inbrowser=True)


if __name__ == "__main__":
    main()
