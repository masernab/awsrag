# AWS RAG

RAG pipeline over AWS documentation (markdown files).

## Installation

Requirements:

- Python 3.12 or newer.
- [uv](https://docs.astral.sh/uv/) to manage dependencies and run the code.
- An OpenAI API key (needed by `answer.py`).

Steps:

```bash
# 1. Clone the repository and enter it
git clone <repo-url>
cd my_aws_rag

# 2. Create the virtual environment and install dependencies
uv sync

# 3. Create your .env file from the template and set your key
cp .env.example .env        # PowerShell: Copy-Item .env.example .env
```

Then edit `.env`:

```dotenv
OPENAI_API_KEY=sk-...
```

The first time you ingest or query, the local embedding model `all-MiniLM-L6-v2` and the reranker `cross-encoder/ms-marco-MiniLM-L6-v2` are downloaded from Hugging Face, so the first run takes longer.

## Quick start

One command prepares everything that is missing and opens the chat UI in the browser:

```bash
uv run my-aws-rag
```

It runs these steps in order:

1. Cleans `aws_docs/` into `aws_docs_clean/`, unless `aws_docs_clean/` already has markdown files.
2. Ingests the cleaned docs into `vector_db/`, unless the vector store already exists.
3. Launches the Gradio chat UI at http://127.0.0.1:7860 and opens it in the browser.

It stops early if `OPENAI_API_KEY` is not set. To redo the cleaning and ingestion (for example after changing the source docs or the chunking settings), run:

```bash
uv run my-aws-rag --rebuild
```

## Usage

To run each step on its own, use the commands below from the project root. The typical order is:

1. Clean the markdown → `aws_docs_clean/`
2. (Optional) Estimate tokens and cost
3. Ingest → `vector_db/`
4. (Optional) Visualize the vector store
5. Retrieve chunks or ask questions
6. Evaluate retrieval and answers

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

### 2. Estimate tokens and cost (optional)

```bash
uv run python -m my_aws_rag.estimates
```

Prints the number of files, characters and tokens (`o200k_base` encoding) in `aws_docs_clean/`, and the estimated cost of embedding them with a paid model. Change `PRICE_PER_MILLION_TOKENS` in `estimates.py` to match the model you plan to use.

### 3. Run the ingestion

```bash
uv run python -m my_aws_rag.ingest
```

This:

1. Loads every `.md` file under `aws_docs_clean/`. Each document gets a `doc_type` metadata field: the name of its top-level subfolder, or `general` if the file sits directly in `aws_docs_clean/`.
2. Splits the documents into chunks of 1000 characters with 200 characters of overlap (`CHUNK_SIZE` and `CHUNK_OVERLAP` settings).
3. Embeds the chunks with the configured embedding model (default `all-MiniLM-L6-v2`, local and free) and stores them in `vector_db/<provider>__<model>/`.

Every run **deletes that model's collection and rebuilds it from scratch**. Re-run ingestion whenever you change the cleaned docs or the chunking settings. Each embedding model has its own folder, so switching models never mixes vectors: ingest once per model and switch back and forth freely (see [Configuration](#configuration)).

### 4. Visualize the vector store (optional)

```bash
uv run python -m my_aws_rag.ingest --visualize
```

Skips ingestion and reads the existing `vector_db/`. It projects all embeddings to 3D with t-SNE and opens an interactive Plotly chart in the browser, with one color per `doc_type`. Hover over a point to see the start of its chunk. It also prints how many chunks there are of each `doc_type`.

Notes:

- Run the ingestion first; otherwise the command exits with an error.
- t-SNE can take several minutes on a large store.

### 5. Retrieve chunks (no LLM)

Useful to check what the retriever finds for a question before involving the LLM:

```bash
uv run python -m my_aws_rag.retrieve "How do I enable versioning on an S3 bucket?"

# Return a different number of chunks (default: RETRIEVAL_K setting)
uv run python -m my_aws_rag.retrieve "What is an IAM role?" -k 8
```

Each result shows its rank, `doc_type`, source file, reranker score and chunk text.

Retrieval works in two stages:

1. **Vector search**: the question is embedded and the `RERANK_FETCH_K` closest chunks (default 30) are fetched from `vector_db/`. Fast, but approximate, because the question and each chunk were embedded separately.
2. **Reranking**: the cross-encoder `cross-encoder/ms-marco-MiniLM-L6-v2` reads the question and each candidate chunk together and scores how relevant the chunk is. The chunks are sorted by that score and the best `k` are kept.

The score is a raw logit, not a probability, so it can be negative: only the order matters (higher is more relevant). Reranking always runs; it lives in `src/my_aws_rag/rerank.py`.

### 6. Ask a question (RAG answer)

```bash
uv run python -m my_aws_rag.answer "How do I enable versioning on an S3 bucket?"
```

The script retrieves the `RETRIEVAL_K` most relevant chunks (default 10) with vector search plus reranking (see [Retrieve chunks](#5-retrieve-chunks-no-llm)), adds them to an AWS-expert system prompt and sends the question to the configured LLM (`LLM_MODEL`). It prints the answer followed by the context chunks used, so you can check where the answer came from. The model answers in the language of the question.

Wrap the question in quotes so the shell passes it as a single argument.

#### Asking from Python, with conversation history

`answer_question` also accepts the previous turns of a conversation. All previous user messages are combined with the new question to retrieve context:

```python
from my_aws_rag.answer import answer_question, print_answer

history = [
    {"role": "user", "content": "What is Amazon S3?"},
    {"role": "assistant", "content": "Amazon S3 is an object storage service..."},
]
response, docs = answer_question("How do I enable versioning on it?", history)
print_answer(response, docs)
```

#### Changing the behaviour

- System prompt: edit `SYSTEM_PROMPT` in `answer.py`. Keep the `{context}` placeholder, which is where the retrieved chunks go.
- Number of chunks, reranker, LLM, embeddings and chunking: see [Configuration](#configuration).

### 7. Chat UI (Gradio)

```bash
uv run python -m my_aws_rag.app
```

Open http://127.0.0.1:7860 in the browser. Type a question and press Enter or **Send**:

- The answer appears in the chat. Follow-up questions use the conversation history.
- Below the chat, **Retrieved documents** lists the chunks used for the last answer (rank, `doc_type` and source file).
- Click a document to open a modal with the retrieved chunk and the full source markdown file from `aws_docs_clean/`. **Close** hides it.
- **Clear** resets the chat and the document list.

### 8. Evaluate the RAG

The test set lives in `evaluation/tests.jsonl`: one question per line, with the keywords the retrieved context should contain, a reference answer, a category (`direct_fact`, `numerical`, `temporal`, `comparative`, `relationship`, `spanning`, `holistic`) and the source docs.

Two evaluations are available, and they can be run separately:

- **Retrieval** (no LLM, free): for each question, the retrieved chunks are scored against its keywords with **MRR** (how high the first chunk with the keyword ranks), **nDCG** (quality of the whole ranking) and **keyword coverage** (share of keywords found in any chunk).
- **Answers** (LLM judge): the RAG answers each question, and the configured LLM grades the answer against the reference answer for **accuracy**, **completeness** and **relevance**, from 1 to 5. Each question costs two LLM calls.

#### Evaluation UI (Gradio)

```bash
uv run python -m my_aws_rag.eval_app
```

Opens in the browser. The header shows the embedding model, reranker and LLM in use. At the top, choose the categories to include and a **Max questions** limit (0 = all). Then:

- **Retrieval** tab: pick `k` (chunks kept after reranking) and click **Run retrieval evaluation**. Shows the overall metrics, a bar chart per category, a box plot of per-question MRR, a sortable per-question table and a CSV download.
- **Answers (LLM judge)** tab: click **Run answer evaluation**. Shows the average scores, a bar chart per category, the distribution of 1–5 scores, a per-question table with the generated answer and the judge's feedback, and a CSV download. Try a small **Max questions** first to keep costs down. A question that fails is recorded in the table and left out of the averages.

#### Evaluation from the command line

```bash
# Retrieval only, over the whole test set
uv run python -m my_aws_rag.evaluation

# Different number of chunks (default: RETRIEVAL_K setting)
uv run python -m my_aws_rag.evaluation -k 5

# Retrieval and answers
uv run python -m my_aws_rag.evaluation --answers
```

Prints the averages per category and an `ALL` line.

Besides the metrics, you can still check quality by hand with `retrieve`, `answer` and `ingest --visualize`.

## Configuration

All settings live in one place, `src/my_aws_rag/config.py`, with sensible defaults. Override any of them without touching code, either in `.env` or as an environment variable (see `.env.example` for the full list):

| Setting | Default | Notes |
| --- | --- | --- |
| `EMBEDDING_PROVIDER` | `huggingface` | `huggingface` or `openai` |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | e.g. `text-embedding-3-large` with `openai` |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `1000` / `200` | Re-ingest with `--rebuild` after changing |
| `RETRIEVAL_K` | `10` | Chunks sent to the LLM, after reranking |
| `RERANKER_MODEL` | `cross-encoder/ms-marco-MiniLM-L6-v2` | Cross-encoder from Hugging Face |
| `RERANK_FETCH_K` | `30` | Candidates fetched by vector search before reranking; more can surface missed chunks but is slower |
| `LLM_PROVIDER` | `openai` | |
| `LLM_MODEL` | `gpt-6-luna` | |
| `LLM_TEMPERATURE` | `0` | |
| `LLM_REASONING_EFFORT` | `none` | Leave empty for models without reasoning |

Show the active configuration:

```bash
uv run python -m my_aws_rag.config
```

Try a different model for a single run (Bash syntax; in PowerShell set `$env:LLM_MODEL = "..."` first):

```bash
LLM_MODEL=gpt-6-luna-mini uv run python -m my_aws_rag.answer "What is an IAM role?"
```

Switching the embedding model: set `EMBEDDING_PROVIDER` / `EMBEDDING_MODEL` and run `uv run python -m my_aws_rag.ingest` once. The vectors go to their own folder (`vector_db/openai__text-embedding-3-large/`, for example), and every module reads from the folder that matches the configured model.

To add a new provider (e.g. Anthropic or Ollama), add its name to the `Literal` in `config.py` and a branch in `src/my_aws_rag/providers.py`.

## Troubleshooting

- **The answer or retrieve step finds nothing, or fails to open the store**: run the ingestion for the configured embedding model first; `vector_db/<provider>__<model>/` must exist.
- **Authentication errors from OpenAI**: check that `.env` exists in the project root and has a valid `OPENAI_API_KEY`.
