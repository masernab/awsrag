"""Load the RAG evaluation questions from evaluation/tests.jsonl."""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from my_aws_rag.config import PROJECT_ROOT

TESTS_FILE = PROJECT_ROOT / "evaluation" / "tests.jsonl"

Category = Literal[
    "direct_fact",
    "numerical",
    "temporal",
    "comparative",
    "relationship",
    "spanning",
    "holistic",
]


class TestQuestion(BaseModel):
    """One evaluation question with the facts a good retrieval must surface."""

    question: str = Field(description="Question sent to the RAG.")
    keywords: list[str] = Field(description="Terms the retrieved context should contain.")
    reference_answer: str = Field(description="Ground-truth answer for the question.")
    category: Category = Field(description="Kind of question, used to group results.")
    sources: list[str] = Field(description="Docs (relative to the knowledge base) that hold the answer.")


def load_tests(path: Path = TESTS_FILE) -> list[TestQuestion]:
    """Parse every non-empty line of the JSONL file into a TestQuestion."""
    with path.open(encoding="utf-8") as file:
        return [TestQuestion.model_validate_json(line) for line in file if line.strip()]


if __name__ == "__main__":
    tests = load_tests()
    print(f"Loaded {len(tests)} test questions from {TESTS_FILE}")
