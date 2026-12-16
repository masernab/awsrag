import argparse
import os
from collections import Counter
from pathlib import Path

import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sklearn.manifold import TSNE

MODEL = "gpt-6-luna"
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
# EMBEDDING_MODEL_NAME = "text-embedding-3-large"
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
        chunk_size=chunk_size, chunk_overlap=chunk_overlap
    )
    chunks = text_splitter.split_documents(documents)
    print(f"Split {len(documents)} documents into {len(chunks):,} chunks")

    return chunks


def create_vectors_and_store(chunks: list[Document]):
    embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL_NAME)
    # embeddings = OpenAIEmbeddings(model="text-embedding-3-large")

    if os.path.exists(DB_NAME):
        Chroma(
            persist_directory=DB_NAME, embedding_function=embeddings
        ).delete_collection()

    vectorstore = Chroma.from_documents(
        documents=chunks, embedding=embeddings, persist_directory=DB_NAME
    )
    print(f"Vectorstore created with {vectorstore._collection.count()} documents")


def visualize_vectorstore(random_state=42):
    """Project the stored embeddings to 3D with t-SNE and show them colored by doc_type."""
    if not os.path.exists(DB_NAME):
        raise SystemExit(
            f"No vector store found at {DB_NAME}. Run ingest without --visualize first."
        )

    embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL_NAME)
    # embeddings = OpenAIEmbeddings(model="text-embedding-3-large")
    collection = Chroma(
        persist_directory=DB_NAME, embedding_function=embeddings
    )._collection
    result = collection.get(include=["embeddings", "documents", "metadatas"])

    vectors = np.array(result["embeddings"])  # shape: (n_chunks, embedding_dim)
    documents = result["documents"]
    doc_types = [metadata["doc_type"] for metadata in result["metadatas"]]
    print(f"Loaded {vectors.shape[0]:,} vectors of dimension {vectors.shape[1]}")
    print(Counter(doc_types))

    # Assign one color per doc_type, whatever folders exist in the knowledge base.
    unique_types = sorted(set(doc_types))
    palette = px.colors.qualitative.Plotly
    color_by_type = {t: palette[i % len(palette)] for i, t in enumerate(unique_types)}

    # Perplexity must be smaller than the number of samples.
    perplexity = min(30, len(vectors) - 1)
    tsne = TSNE(n_components=3, random_state=random_state, perplexity=perplexity)
    reduced_vectors = tsne.fit_transform(vectors)

    # One trace per doc_type so the legend shows what each color means.
    fig = go.Figure()
    for doc_type in unique_types:
        indices = [i for i, t in enumerate(doc_types) if t == doc_type]
        fig.add_trace(
            go.Scatter3d(
                x=reduced_vectors[indices, 0],
                y=reduced_vectors[indices, 1],
                z=reduced_vectors[indices, 2],
                mode="markers",
                name=doc_type,
                marker={"size": 5, "color": color_by_type[doc_type], "opacity": 0.8},
                text=[
                    f"Type: {doc_type}<br>Text: {documents[i][:100]}..."
                    for i in indices
                ],
                hoverinfo="text",
            )
        )

    fig.update_layout(
        title="3D Chroma Vector Store Visualization",
        scene={"xaxis_title": "x", "yaxis_title": "y", "zaxis_title": "z"},
        width=900,
        height=700,
        margin={"r": 10, "b": 10, "l": 10, "t": 40},
    )
    fig.show()


def main():
    parser = argparse.ArgumentParser(
        description="Build the vector store from the cleaned docs."
    )
    parser.add_argument(
        "--visualize",
        action="store_true",
        help="Skip ingestion and show a 3D t-SNE plot of the existing vector store.",
    )
    args = parser.parse_args()

    if args.visualize:
        visualize_vectorstore()
        return

    documents = load_documents()
    chunks = create_chunks(documents=documents)
    create_vectors_and_store(chunks=chunks)


if __name__ == "__main__":
    main()
