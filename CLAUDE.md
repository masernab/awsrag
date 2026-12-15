# CLAUDE.md

## Project

RAG pipeline over AWS documentation (markdown files).

- `aws_docs/` — raw markdown source (never modify).
- `aws_docs_clean/` — output of the cleaning step.
- `src/my_aws_rag/` — Python package. Run modules with `uv run python -m my_aws_rag.<module>`.
- `steps.txt` — pipeline roadmap: clean → chunk → embed → store → retrieve → LLM + context → evaluate.

## Rules

- **Everything in the codebase must be written in English**: function, class, variable and module names, docstrings, comments, log/print messages, progress-bar labels, CLI help text, and commit messages. This applies even when the user talks to you in another language.
- Use `uv` for dependencies and running code (`uv add <pkg>`, `uv run ...`).
