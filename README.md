# my_aws_rag

RAG pipeline over AWS documentation (markdown files).

## Project layout

- `aws_docs/` — raw markdown source (never modified).
- `aws_docs_clean/` — output of the cleaning step.
- `vector_db/` — persisted Chroma vector store, created by the ingest step (git-ignored).
- `src/my_aws_rag/` — Python package:
  - `cleaning.py` — cleans the raw markdown.
  - `estimates.py` — counts tokens in the knowledge base and estimates embedding cost.
  - `ingest.py` — loads, chunks and embeds the cleaned docs into Chroma; also visualizes the store.
  - `retrieve.py` — CLI to query the vector store and inspect the returned chunks.
  - `answer.py` — RAG answer: retrieves context and asks the LLM.
  - `app.py` — Gradio chat UI on top of `answer.py`.
- `steps.txt` — pipeline roadmap: clean → chunk → embed → store → retrieve → LLM + context → evaluate.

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

The first time you ingest or query, the local embedding model `all-MiniLM-L6-v2` is downloaded from Hugging Face, so the first run takes longer.

## Usage

Run all commands from the project root. The typical order is:

1. Clean the markdown → `aws_docs_clean/`
2. (Optional) Estimate tokens and cost
3. Ingest → `vector_db/`
4. (Optional) Visualize the vector store
5. Retrieve chunks or ask questions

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
2. Splits the documents into chunks of 1000 characters with 200 characters of overlap (`CHUNK_SIZE` and `CHUNK_OVERLAP` in `ingest.py`).
3. Embeds the chunks with `all-MiniLM-L6-v2` (local, free) and stores them in `vector_db/`.

Every run **deletes the existing collection and rebuilds it from scratch**. Re-run ingestion whenever you change the cleaned docs, the chunking settings or the embedding model.

To use OpenAI embeddings instead, switch the commented lines in `ingest.py` (`EMBEDDING_MODEL_NAME` / `OpenAIEmbeddings`). The same embedding model must be used in `retrieve.py` and `answer.py`, otherwise queries will not match the stored vectors.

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

# Return more chunks (default: 4)
uv run python -m my_aws_rag.retrieve "What is an IAM role?" -k 8
```

Each result shows its rank, `doc_type`, source file and chunk text.

### 6. Ask a question (RAG answer)

```bash
uv run python -m my_aws_rag.answer "How do I enable versioning on an S3 bucket?"
```

The script retrieves the 10 most relevant chunks (`RETRIEVAL_K` in `answer.py`), adds them to an AWS-expert system prompt and sends the question to the LLM (`MODEL` in `answer.py`). It prints the answer followed by the context chunks used, so you can check where the answer came from. The model answers in the language of the question.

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
- Number of chunks sent to the LLM: `RETRIEVAL_K` in `answer.py`.
- LLM: `MODEL` in `answer.py`.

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

Not implemented yet: evaluation is the last step of the roadmap in `steps.txt`. Until then, check quality by hand:

1. Use `retrieve` to confirm the right chunks come back for a question.
2. Use `answer` and compare the answer with the printed context chunks.
3. Use `ingest --visualize` to check that documents of the same `doc_type` cluster together.

## Troubleshooting

- **The answer or retrieve step finds nothing, or fails to open the store**: run the ingestion first; `vector_db/` must exist.
- **Authentication errors from OpenAI**: check that `.env` exists in the project root and has a valid `OPENAI_API_KEY`.
- **Irrelevant chunks after changing the embedding model**: re-run the ingestion so the stored vectors use the same model as the query.
