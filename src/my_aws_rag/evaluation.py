"""Evaluate retrieval quality against the test set.

A retrieved chunk is relevant to a keyword when it contains that keyword
(case-insensitive). Each metric is computed per keyword and averaged over the
question's keywords:

- MRR: reciprocal rank of the first chunk that contains the keyword.
- nDCG: binary-relevance nDCG of the ranking for the keyword.
- Keyword coverage: share of keywords found in at least one retrieved chunk.

Run over the whole test set with:
    uv run python -m my_aws_rag.evaluation
"""

import argparse
import math
from collections import defaultdict

from langchain_core.documents import Document
from pydantic import BaseModel
from tqdm import tqdm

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


def main():
    parser = argparse.ArgumentParser(description="Evaluate retrieval on the test set.")
    parser.add_argument(
        "-k",
        type=int,
        default=None,
        help="Number of chunks to retrieve (default: RETRIEVAL_K setting).",
    )
    args = parser.parse_args()

    tests = load_tests()
    retriever = load_retriever(k=args.k)
    results_by_category: dict[str, list[RetrievalEval]] = defaultdict(list)
    for test in tqdm(tests, desc="Evaluating retrieval"):
        results_by_category[test.category].append(evaluate_retrieval(test, retriever))

    def summarize(label: str, results: list[RetrievalEval]):
        n = len(results)
        print(
            f"{label:14} n={n:<3} "
            f"MRR={sum(r.mrr for r in results) / n:.3f}  "
            f"nDCG={sum(r.ndcg for r in results) / n:.3f}  "
            f"coverage={sum(r.keyword_coverage for r in results) / n:.1%}"
        )

    for category, results in sorted(results_by_category.items()):
        summarize(category, results)
    summarize("ALL", [r for results in results_by_category.values() for r in results])


if __name__ == "__main__":
    main()
