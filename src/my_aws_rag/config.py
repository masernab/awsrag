"""Central configuration for the RAG pipeline.

Every value has a default here and can be overridden with an environment
variable of the same name (case-insensitive) or a line in the project's .env
file, e.g.:

    EMBEDDING_PROVIDER=openai
    EMBEDDING_MODEL=text-embedding-3-large
    LLM_MODEL=gpt-6-luna
    RETRIEVAL_K=8

Print the active configuration with:
    uv run python -m my_aws_rag.config
"""

import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"

# Export .env into os.environ so provider SDKs (e.g. OPENAI_API_KEY) can see it.
load_dotenv(ENV_FILE)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore"
    )

    # --- Paths ----------------------------------------------------------------
    raw_docs_dir: Path = PROJECT_ROOT / "aws_docs"
    clean_docs_dir: Path = PROJECT_ROOT / "aws_docs_clean"
    vector_db_root: Path = PROJECT_ROOT / "vector_db"

    # --- Chunking -------------------------------------------------------------
    chunk_size: int = 1000
    chunk_overlap: int = 200

    # --- Embeddings -----------------------------------------------------------
    embedding_provider: Literal["huggingface", "openai"] = "huggingface"
    embedding_model: str = "all-MiniLM-L6-v2"

    # --- Retrieval ------------------------------------------------------------
    retrieval_k: int = 10

    # --- Reranking ------------------------------------------------------------
    # RERANK_FETCH_K candidates are retrieved from the vector store and a
    # cross-encoder keeps the best RETRIEVAL_K of them.
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L6-v2"
    rerank_fetch_k: int = 30

    # --- LLM ------------------------------------------------------------------
    llm_provider: Literal["openai"] = "openai"
    llm_model: str = "gpt-6-luna"
    llm_temperature: float = 0.0
    # Only sent when set; leave empty for models that do not support it.
    llm_reasoning_effort: str | None = "none"

    @property
    def vector_db_dir(self) -> Path:
        """One vector store per embedding model, so switching models never mixes vectors."""
        slug = re.sub(r"[^A-Za-z0-9._-]+", "_", self.embedding_model)
        return self.vector_db_root / f"{self.embedding_provider}__{slug}"

    @property
    def needs_openai_key(self) -> bool:
        return "openai" in (self.embedding_provider, self.llm_provider)


@lru_cache
def get_settings() -> Settings:
    return Settings()


if __name__ == "__main__":
    settings = get_settings()
    for name, value in settings.model_dump().items():
        print(f"{name.upper():24} {value}")
    print(f"{'VECTOR_DB_DIR':24} {settings.vector_db_dir}")
