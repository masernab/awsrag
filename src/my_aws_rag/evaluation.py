"""Evaluate retrieval quality against the test set.

A retrieved chunk is relevant to a keyword when it contains that keyword
(case-insensitive). Each metric is computed per keyword and averaged over the
question's keywords:

- MRR: reciprocal rank of the first chunk that contains the keyword.
- nDCG: binary-relevance nDCG of the ranking for the keyword.
- Keyword coverage: share of keywords found in at least one retrieved chunk.

Answers are graded by an LLM judge that compares the RAG answer with the
reference answer and scores accuracy, completeness and relevance from 1 to 5.

Run over the whole test set with:
    uv run python -m my_aws_rag.evaluation             # retrieval only
    uv run python -m my_aws_rag.evaluation --answers   # retrieval and answers
    uv run python -m my_aws_rag.eval_app               # Gradio UI with charts
"""

import argparse
import math
from collections import defaultdict

from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field
from tqdm import tqdm

from my_aws_rag.providers import api_retry, get_llm
from my_aws_rag.retrieve import load_retriever
from my_aws_rag.testset import TestQuestion, load_tests


class RetrievalEval(BaseModel):
    """Retrieval metrics for a single test question."""

    mrr: float
    ndcg: float
    keywords_found: int
    total_keywords: int
    keyword_coverage: float


def reciprocal_rank(keyword: str, chunks: list[Document]) -> float:
    """Return 1/rank of the first chunk containing the keyword, or 0 if none does."""
    keyword = keyword.lower()
    for rank, chunk in enumerate(chunks, start=1):
        if keyword in chunk.page_content.lower():
            return 1.0 / rank
    return 0.0


def ndcg(keyword: str, chunks: list[Document]) -> float:
    """Return the binary-relevance nDCG of the ranking for one keyword."""
    keyword = keyword.lower()
    relevances = [1 if keyword in chunk.page_content.lower() else 0 for chunk in chunks]
    dcg = sum(rel / math.log2(rank + 1) for rank, rel in enumerate(relevances, start=1))
    ideal = sorted(relevances, reverse=True)
    idcg = sum(rel / math.log2(rank + 1) for rank, rel in enumerate(ideal, start=1))
    return dcg / idcg if idcg else 0.0


@api_retry
def evaluate_retrieval(test: TestQuestion, retriever=None) -> RetrievalEval:
    """Retrieve chunks for the test question and score them against its keywords."""
    retriever = retriever or load_retriever()
    chunks = retriever.invoke(test.question)

    ranks = [reciprocal_rank(keyword, chunks) for keyword in test.keywords]
    ndcgs = [ndcg(keyword, chunks) for keyword in test.keywords]
    total = len(test.keywords)
    found = sum(1 for rank in ranks if rank > 0)

    return RetrievalEval(
        mrr=sum(ranks) / total if total else 0.0,
        ndcg=sum(ndcgs) / total if total else 0.0,
        keywords_found=found,
        total_keywords=total,
        keyword_coverage=found / total if total else 0.0,
    )


class AnswerEval(BaseModel):
    """LLM-judge grades for one RAG answer, each from 1 (worst) to 5 (best)."""

    feedback: str = Field(
        description="Brief justification of the scores, naming any wrong or missing facts."
    )
    accuracy: int = Field(
        ge=1,
        le=5,
        description="1-5: how factually correct the answer is compared with the reference answer.",
    )
    completeness: int = Field(
        ge=1,
        le=5,
        description="1-5: how much of the information in the reference answer the answer covers.",
    )
    relevance: int = Field(
        ge=1,
        le=5,
        description="1-5: how directly the answer addresses the question without unrelated content.",
    )


JUDGE_SYSTEM_PROMPT = """
You are an expert evaluator of answers produced by a question-answering system
about Amazon Web Services. Compare the generated answer with the reference
answer, which is the ground truth, and grade it on three criteria from 1 to 5.

Accuracy (factual correctness against the reference answer):
  5 = every fact is correct; 3 = mostly correct with minor errors;
  1 = wrong or contradicts the reference answer.
Completeness (coverage of the information in the reference answer):
  5 = covers every point of the reference answer; 3 = covers about half;
  1 = misses the essential information.
Relevance (focus on the question asked):
  5 = answers the question directly with no unrelated content;
  3 = answers it but with noticeable tangents; 1 = does not address the question.

Extra correct details that are not in the reference answer do not lower the
scores unless they make the answer unfocused. Saying the information is not
available counts as incomplete when the reference answer contains it.
Write the feedback in English.
"""

JUDGE_USER_PROMPT = """
Question:
{question}

Reference answer:
{reference_answer}

Generated answer:
{generated_answer}
"""


@api_retry
def judge_answer(messages: list) -> AnswerEval:
    """Ask the judge LLM to grade an answer, using AnswerEval as the response format."""
    judge = get_llm().with_structured_output(AnswerEval, method="json_schema")
    return judge.invoke(messages)


def evaluate_answer(test: TestQuestion, generated_answer: str | None = None) -> AnswerEval:
    """Grade the RAG answer for the test question against its reference answer.

    The judge uses the configured LLM with AnswerEval as the response format.
    If generated_answer is not given, the RAG is asked the question first.
    """
    if generated_answer is None:
        from my_aws_rag.answer import answer_question

        generated_answer, _ = answer_question(test.question)

    messages = [
        SystemMessage(content=JUDGE_SYSTEM_PROMPT),
        HumanMessage(
            content=JUDGE_USER_PROMPT.format(
                question=test.question,
                reference_answer=test.reference_answer,
                generated_answer=generated_answer,
            )
        ),
    ]
    return judge_answer(messages)


def main():
    parser = argparse.ArgumentParser(description="Evaluate retrieval and answers on the test set.")
    parser.add_argument(
        "-k",
        type=int,
        default=None,
        help="Number of chunks to retrieve (default: RETRIEVAL_K setting).",
    )
    parser.add_argument(
        "--answers",
        action="store_true",
        help="Also generate and grade answers with the LLM judge (two LLM calls per question).",
    )
    args = parser.parse_args()

    tests = load_tests()
    retriever = load_retriever(k=args.k)
    retrieval_by_category: dict[str, list[RetrievalEval]] = defaultdict(list)
    for test in tqdm(tests, desc="Evaluating retrieval"):
        retrieval_by_category[test.category].append(evaluate_retrieval(test, retriever))

    answers_by_category: dict[str, list[AnswerEval]] = defaultdict(list)
    if args.answers:
        for test in tqdm(tests, desc="Evaluating answers"):
            answers_by_category[test.category].append(evaluate_answer(test))

    def summarize_retrieval(label: str, results: list[RetrievalEval]):
        n = len(results)
        print(
            f"{label:14} n={n:<3} "
            f"MRR={sum(r.mrr for r in results) / n:.3f}  "
            f"nDCG={sum(r.ndcg for r in results) / n:.3f}  "
            f"coverage={sum(r.keyword_coverage for r in results) / n:.1%}"
        )

    def summarize_answers(label: str, results: list[AnswerEval]):
        n = len(results)
        print(
            f"{label:14} n={n:<3} "
            f"accuracy={sum(r.accuracy for r in results) / n:.2f}/5  "
            f"completeness={sum(r.completeness for r in results) / n:.2f}/5  "
            f"relevance={sum(r.relevance for r in results) / n:.2f}/5"
        )

    print("\n=== Retrieval ===")
    for category, results in sorted(retrieval_by_category.items()):
        summarize_retrieval(category, results)
    summarize_retrieval("ALL", [r for rs in retrieval_by_category.values() for r in rs])

    if args.answers:
        print("\n=== Answers (LLM judge) ===")
        for category, results in sorted(answers_by_category.items()):
            summarize_answers(category, results)
        summarize_answers("ALL", [r for rs in answers_by_category.values() for r in rs])


if __name__ == "__main__":
    main()
