from glob import glob
from pathlib import Path

import tiktoken

PROJECT_ROOT = Path(__file__).resolve().parents[2]
KNOWLEDGE_BASE_GLOB = str(PROJECT_ROOT / "aws_docs_clean" / "**" / "*.md")
ENCODING_NAME = "o200k_base"
# Price in USD per 1M input tokens. Adjust to the model you plan to use.
PRICE_PER_MILLION_TOKENS = 0.13  # text-embedding-3-large


def gather_the_entire_knowledge_base(files) -> str:
    entire_knowledge_base = ""

    for file_path in files:
        with open(file_path, "r", encoding="utf-8") as f:
            entire_knowledge_base += f.read()
            entire_knowledge_base += "\n\n"

    print(f"Total characters in knowledge base: {len(entire_knowledge_base):,}")

    return entire_knowledge_base


def count_tokens_in_all_documents(entire_knowledge_base) -> int:
    encoding = tiktoken.get_encoding(ENCODING_NAME)
    tokens = encoding.encode(entire_knowledge_base, disallowed_special=())
    token_count = len(tokens)
    print(f"Total tokens ({ENCODING_NAME}): {token_count:,}")

    return token_count


def estimate_cost(token_count, price_per_million_tokens=PRICE_PER_MILLION_TOKENS):
    cost = token_count / 1_000_000 * price_per_million_tokens
    print(f"Estimated cost at ${price_per_million_tokens}/1M tokens: ${cost:,.4f}")

    return cost


def get_estimates(knowledge_base_path):
    files = glob(knowledge_base_path, recursive=True)
    print(f"Found {len(files)} files in the knowledge base")

    entire_knowledge_base = gather_the_entire_knowledge_base(files)

    # if I wish to add all the documents into the query, I would send this amount of tokens
    token_count = count_tokens_in_all_documents(entire_knowledge_base)
    estimate_cost(token_count)


if __name__ == "__main__":
    get_estimates(KNOWLEDGE_BASE_GLOB)
