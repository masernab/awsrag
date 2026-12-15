from glob import glob
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
KNOWLEDGE_BASE_GLOB = str(PROJECT_ROOT / "aws_docs_clean" / "**" / "*.md")


def count_characters_in_all_documents(knowledge_base_path):
    files = glob(knowledge_base_path, recursive=True)
    print(f"Found {len(files)} files in the knowledge base")

    entire_knowledge_base = ""

    for file_path in files:
        with open(file_path, "r", encoding="utf-8") as f:
            entire_knowledge_base += f.read()
            entire_knowledge_base += "\n\n"

    print(f"Total characters in knowledge base: {len(entire_knowledge_base):,}")


if __name__ == "__main__":
    count_characters_in_all_documents(KNOWLEDGE_BASE_GLOB)
