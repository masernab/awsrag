import argparse

from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings

from my_aws_rag.ingest import DB_NAME, EMBEDDING_MODEL_NAME

DEFAULT_K = 4


def load_retriever(k=DEFAULT_K):
    """Open the persisted vector store and return a retriever for the k closest chunks."""
    embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL_NAME)
    vectorstore = Chroma(persist_directory=DB_NAME, embedding_function=embeddings)
    return vectorstore.as_retriever(search_kwargs={"k": k})


def main():
    parser = argparse.ArgumentParser(description="Query the vector database.")
    parser.add_argument("query", help="Question to search for.")
    parser.add_argument(
        "-k", type=int, default=DEFAULT_K, help="Number of chunks to return."
    )
    args = parser.parse_args()

    chunks = load_retriever(k=args.k).invoke(args.query)
    for rank, chunk in enumerate(chunks, start=1):
        print(f"--- #{rank} | {chunk.metadata.get('doc_type')} | {chunk.metadata.get('source')}")
        print(chunk.page_content)
        print()


if __name__ == "__main__":
    main()
