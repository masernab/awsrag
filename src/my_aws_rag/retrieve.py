import argparse

from my_aws_rag.config import get_settings
from my_aws_rag.providers import api_retry, get_vectorstore
from my_aws_rag.rerank import RerankingRetriever


def load_retriever(k=None):
    """Open the persisted vector store and return a retriever for the k best chunks.

    max(k, RERANK_FETCH_K) candidates are fetched by vector similarity and a
    cross-encoder keeps the best k of them.
    """
    settings = get_settings()
    k = k or settings.retrieval_k
    fetch_k = max(k, settings.rerank_fetch_k)
    return RerankingRetriever(
        base_retriever=get_vectorstore().as_retriever(search_kwargs={"k": fetch_k}),
        k=k,
        model_name=settings.reranker_model,
    )


@api_retry
def search(query: str, k=None):
    """Return the k chunks most relevant to the query."""
    return load_retriever(k=k).invoke(query)


def main():
    parser = argparse.ArgumentParser(description="Query the vector database.")
    parser.add_argument("query", help="Question to search for.")
    parser.add_argument(
        "-k",
        type=int,
        default=None,
        help="Number of chunks to return (default: RETRIEVAL_K setting).",
    )
    args = parser.parse_args()

    chunks = search(args.query, k=args.k)
    for rank, chunk in enumerate(chunks, start=1):
        print(
            f"--- #{rank} | {chunk.metadata.get('doc_type')} | "
            f"{chunk.metadata.get('source')} | rerank={chunk.metadata['rerank_score']:.3f}"
        )
        print(chunk.page_content)
        print()


if __name__ == "__main__":
    main()
