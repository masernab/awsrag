"""Rerank retrieved chunks with a cross-encoder.

The vector store compares the query embedding with each chunk embedding, which
is fast but coarse. A cross-encoder reads the query and the chunk together and
outputs a relevance score, which is far more accurate but too slow to run over
the whole corpus. So we retrieve a wider set of candidates from the vector
store (RERANK_FETCH_K) and let the cross-encoder pick the best k of them.

Configure it with:
    RERANKER_MODEL=cross-encoder/ms-marco-MiniLM-L6-v2
    RERANK_FETCH_K=30
"""

from functools import lru_cache

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from sentence_transformers import CrossEncoder

from my_aws_rag.config import get_settings


@lru_cache
def get_cross_encoder(model_name: str) -> CrossEncoder:
    """Load the cross-encoder once per process."""
    return CrossEncoder(model_name)


def rerank(
    query: str, docs: list[Document], top_n: int, model_name: str | None = None
) -> list[Document]:
    """Score each (query, chunk) pair with the cross-encoder and return the top_n chunks.

    The score is stored in each returned chunk's metadata as "rerank_score".
    """
    if not docs:
        return []
    model = get_cross_encoder(model_name or get_settings().reranker_model)
    scores = model.predict([(query, doc.page_content) for doc in docs])
    ranked = sorted(zip(docs, scores), key=lambda pair: pair[1], reverse=True)
    return [
        Document(
            page_content=doc.page_content,
            metadata={**doc.metadata, "rerank_score": float(score)},
            id=doc.id,
        )
        for doc, score in ranked[:top_n]
    ]


class RerankingRetriever(BaseRetriever):
    """Fetch candidates with a base retriever, then keep the k best after reranking."""

    base_retriever: BaseRetriever
    k: int
    model_name: str

    def _get_relevant_documents(
        self, query: str, *, run_manager: CallbackManagerForRetrieverRun
    ) -> list[Document]:

        # get unranked documents
        candidates = self.base_retriever.invoke(
            query, config={"callbacks": run_manager.get_child()}
        )

        # return ranked documents
        return rerank(query, candidates, self.k, self.model_name)
