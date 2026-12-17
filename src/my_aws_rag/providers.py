"""Factories that build the embedding model, vector store and LLM from the settings.

To support a new provider, add it to the matching Literal in config.py and a
branch here; nothing else in the pipeline needs to change.
"""

from langchain_chroma import Chroma
from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel

from my_aws_rag.config import Settings, get_settings


def get_embeddings(settings: Settings | None = None) -> Embeddings:
    settings = settings or get_settings()
    if settings.embedding_provider == "huggingface":
        from langchain_huggingface import HuggingFaceEmbeddings

        return HuggingFaceEmbeddings(model_name=settings.embedding_model)
    if settings.embedding_provider == "openai":
        from langchain_openai import OpenAIEmbeddings

        return OpenAIEmbeddings(model=settings.embedding_model)
    raise ValueError(f"Unknown embedding provider: {settings.embedding_provider}")


def get_vectorstore(settings: Settings | None = None) -> Chroma:
    """Open the vector store that belongs to the configured embedding model."""
    settings = settings or get_settings()
    return Chroma(
        persist_directory=str(settings.vector_db_dir),
        embedding_function=get_embeddings(settings),
    )


def get_llm(settings: Settings | None = None) -> BaseChatModel:
    settings = settings or get_settings()
    if settings.llm_provider == "openai":
        from langchain_openai import ChatOpenAI

        kwargs = {}
        if settings.llm_reasoning_effort:
            kwargs["reasoning_effort"] = settings.llm_reasoning_effort
        return ChatOpenAI(
            model=settings.llm_model, temperature=settings.llm_temperature, **kwargs
        )
    raise ValueError(f"Unknown LLM provider: {settings.llm_provider}")
