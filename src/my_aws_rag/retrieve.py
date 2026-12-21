import argparse

from my_aws_rag.config import get_settings
from my_aws_rag.providers import api_retry, get_vectorstore


def load_retriever(k=None):
    """Open the persisted vector store and return a retriever for the k closest chunks."""
    k = k or get_settings().retrieval_k
    return get_vectorstore().as_retriever(search_kwargs={"k": k})


@api_retry
def search(query: str, k=None):
    """Return the k chunks closest to the query."""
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
        print(f"--- #{rank} | {chunk.metadata.get('doc_type')} | {chunk.metadata.get('source')}")
        print(chunk.page_content)
        print()


if __name__ == "__main__":
    main()
