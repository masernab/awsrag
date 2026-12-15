# my_aws_rag

RAG pipeline over AWS documentation (markdown files).

## Project layout

- `aws_docs/` — raw markdown source (never modified).
- `aws_docs_clean/` — output of the cleaning step.
- `src/my_aws_rag/` — Python package.
- `steps.txt` — pipeline roadmap: clean → chunk → embed → store → retrieve → LLM + context → evaluate.

## Setup

Dependencies are managed with [uv](https://docs.astral.sh/uv/):

```bash
uv sync
```

## Usage

Run all commands from the project root.

### 1. Clean the markdown

```bash
# Default paths: aws_docs -> aws_docs_clean
uv run python -m my_aws_rag.cleaning

# Custom paths
uv run python -m my_aws_rag.cleaning IN_DIR OUT_DIR
```

The script recursively processes every `.md` file in the input directory and writes the result to the output directory, keeping the same subfolder structure. Files that already exist in the output are overwritten.

The cleaning step:

- Normalizes Unicode (ligatures, non-breaking spaces, curly quotes).
- Removes HTML anchors, "Topics" link lists and "Return to ..." lines.
- Removes images and turns links into plain text.
- Strips leftover HTML tags (`<br />` becomes a space).
- Collapses extra whitespace and blank lines while preserving headings.

To keep links, call the function from Python (this option is not available on the command line):

```python
from pathlib import Path
from my_aws_rag.cleaning import clean_directory

clean_directory(Path("aws_docs"), Path("aws_docs_clean"), keep_links=True)
```
