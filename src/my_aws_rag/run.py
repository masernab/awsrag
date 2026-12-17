"""Run the whole pipeline (clean -> ingest) as needed and launch the Gradio chat UI."""

import argparse
import os
import sys
from pathlib import Path

from my_aws_rag.config import get_settings

settings = get_settings()
RAW_DOCS_DIR = settings.raw_docs_dir
CLEAN_DOCS_DIR = settings.clean_docs_dir
VECTOR_DB_DIR = settings.vector_db_dir


def has_markdown(directory: Path) -> bool:
    return directory.is_dir() and any(directory.rglob("*.md"))


def run_cleaning(force: bool) -> None:
    from my_aws_rag.cleaning import clean_directory

    if not force and has_markdown(CLEAN_DOCS_DIR):
        print(f"[1/3] Cleaned docs found in {CLEAN_DOCS_DIR.name}/, skipping cleaning.")
        return
    if not has_markdown(RAW_DOCS_DIR):
        sys.exit(f"No markdown files found in {RAW_DOCS_DIR}. Cannot build the knowledge base.")

    print("[1/3] Cleaning markdown...")
    written = clean_directory(RAW_DOCS_DIR, CLEAN_DOCS_DIR)
    print(f"{len(written)} cleaned files written to {CLEAN_DOCS_DIR.name}/")


def run_ingestion(force: bool) -> None:
    if not force and VECTOR_DB_DIR.is_dir() and any(VECTOR_DB_DIR.iterdir()):
        print(
            f"[2/3] Vector store found in {VECTOR_DB_DIR.parent.name}/{VECTOR_DB_DIR.name}/, "
            "skipping ingestion."
        )
        return

    from my_aws_rag.ingest import (
        create_chunks,
        create_vectors_and_store,
        load_documents,
    )

    print("[2/3] Ingesting docs into the vector store (this can take a while)...")
    documents = load_documents()
    chunks = create_chunks(documents=documents)
    create_vectors_and_store(chunks=chunks)


def launch_app() -> None:
    from my_aws_rag.app import CSS, build_app

    print("[3/3] Launching the Gradio chat UI...")
    build_app().launch(css=CSS, inbrowser=True)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Prepare the knowledge base if needed and launch the Gradio chat UI."
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Re-run cleaning and ingestion even if their outputs already exist.",
    )
    args = parser.parse_args()

    if settings.needs_openai_key and not os.getenv("OPENAI_API_KEY"):
        sys.exit("OPENAI_API_KEY is not set. Create a .env file in the project root with your key.")

    print(
        f"Embeddings: {settings.embedding_provider}:{settings.embedding_model} | "
        f"LLM: {settings.llm_provider}:{settings.llm_model} | k={settings.retrieval_k}"
    )

    run_cleaning(force=args.rebuild)
    run_ingestion(force=args.rebuild)
    launch_app()


if __name__ == "__main__":
    main()
