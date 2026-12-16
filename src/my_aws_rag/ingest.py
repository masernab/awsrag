from collections import Counter
from pathlib import Path

from dotenv import load_dotenv
from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter


MODEL = "gpt-6-luna"
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_NAME = str(PROJECT_ROOT / "vector_db")
KNOWLEDGE_BASE_PATH = str(PROJECT_ROOT / "aws_docs_clean")
ROOT_DOC_TYPE = "general"
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200

load_dotenv(override=True)


def get_doc_type(source, base_path=KNOWLEDGE_BASE_PATH):
    """Return the top-level subfolder of a file, or ROOT_DOC_TYPE if it sits in the base folder."""
    relative_parts = Path(source).relative_to(base_path).parts
    return relative_parts[0] if len(relative_parts) > 1 else ROOT_DOC_TYPE


def load_documents():
    loader = DirectoryLoader(
        KNOWLEDGE_BASE_PATH,
        glob="**/*.md",
        loader_cls=TextLoader,
        loader_kwargs={"encoding": "utf-8"},
    )
    documents = loader.load()
    for doc in documents:
        doc.metadata["doc_type"] = get_doc_type(doc.metadata["source"])

    return documents


def create_chunks(documents, chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP):
    """Split documents into overlapping chunks, preferring markdown boundaries."""
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n## ", "\n### ", "\n#### ", "\n\n", "\n", ". ", " ", ""],
        add_start_index=True,
    )
    chunks = text_splitter.split_documents(documents)
    print(f"Split {len(documents)} documents into {len(chunks):,} chunks")

    return chunks


if __name__ == "__main__":
    documents = load_documents()
    chunks = create_chunks(documents)
    print(Counter(chunk.metadata["doc_type"] for chunk in chunks))
