"""Gradio chat UI for the AWS RAG: ask questions and inspect the retrieved documents."""

from pathlib import Path

import gradio as gr
from langchain_core.documents import Document

from my_aws_rag.answer import answer_question
from my_aws_rag.config import get_settings

KNOWLEDGE_BASE_PATH = get_settings().clean_docs_dir

CSS = """
#doc-modal {
    position: fixed !important;
    top: 5vh;
    left: 10vw;
    width: 80vw !important;
    max-width: 80vw !important;
    height: 90vh;
    z-index: 1000;
    overflow-y: auto;
    flex-wrap: nowrap !important;
    padding: 24px;
    background: var(--background-fill-primary);
    border: 1px solid var(--border-color-primary);
    border-radius: 12px;
    /* The huge spread shadow doubles as a dimmed backdrop behind the modal. */
    box-shadow: 0 0 0 100vmax rgba(0, 0, 0, 0.6);
}
#doc-modal > * {
    flex-shrink: 0 !important;
}
#doc-modal-chunk {
    padding: 12px;
    border-left: 4px solid var(--color-accent);
    background: var(--background-fill-secondary);
    border-radius: 6px;
}
#doc-modal-full {
    max-height: 55vh;
    overflow-y: auto;
    padding: 12px;
    border: 1px solid var(--border-color-primary);
    border-radius: 6px;
}
.doc-button {
    text-align: left !important;
    justify-content: flex-start !important;
}
"""


def message_text(content) -> str:
    """Return the plain text of a chat message, whatever format Gradio gives it in."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(
            part.get("text", "") for part in content if isinstance(part, dict)
        )
    return str(content)


def to_plain_history(history: list[dict]) -> list[dict]:
    """Convert Gradio chat history into the {role, content} dicts answer_question expects."""
    return [
        {"role": m["role"], "content": message_text(m["content"])} for m in history
    ]


def relative_source(source: str) -> str:
    """Return the source path relative to the knowledge base, or the raw path."""
    try:
        return Path(source).relative_to(KNOWLEDGE_BASE_PATH).as_posix()
    except ValueError:
        return source


def serialize_docs(docs: list[Document]) -> list[dict]:
    """Turn retrieved LangChain documents into plain dicts that can live in gr.State."""
    return [
        {
            "rank": rank,
            "doc_type": doc.metadata.get("doc_type", "unknown"),
            "source": relative_source(doc.metadata.get("source", "")),
            "abs_source": doc.metadata.get("source", ""),
            "chunk": doc.page_content,
        }
        for rank, doc in enumerate(docs, start=1)
    ]


def read_full_document(path: str) -> str:
    """Read the full markdown file a chunk came from."""
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError as error:
        return f"*Could not read `{path}`: {error}*"


def respond(message: str, history: list[dict]):
    """Answer the question with RAG and return the updated chat and retrieved docs."""
    history = to_plain_history(history or [])
    if not message or not message.strip():
        return "", history, gr.skip()

    response, docs = answer_question(message, history)
    history = history + [
        {"role": "user", "content": message},
        {"role": "assistant", "content": response},
    ]
    return "", history, serialize_docs(docs)


def open_modal(doc: dict):
    """Fill the modal with the chunk and its full source document, and show it."""
    title = f"### #{doc['rank']} · `{doc['source']}`\n**doc_type:** {doc['doc_type']}"
    return (
        title,
        doc["chunk"],
        read_full_document(doc["abs_source"]),
        gr.update(visible=True),
    )


def close_modal():
    return gr.update(visible=False)


def clear_chat():
    """Reset the chat, the retrieved documents and the modal."""
    return [], [], gr.update(visible=False)


def build_app() -> gr.Blocks:
    with gr.Blocks(title="AWS Docs RAG") as demo:
        gr.Markdown("# AWS Docs Assistant\nAsk a question about AWS documentation.")

        chatbot = gr.Chatbot(label="Chat", height=450)
        with gr.Row():
            question = gr.Textbox(
                placeholder="How do I enable versioning on an S3 bucket?",
                show_label=False,
                scale=8,
                autofocus=True,
            )
            send = gr.Button("Send", variant="primary", scale=1)
            clear = gr.Button("Clear", scale=1)

        docs_state = gr.State([])

        # Modal: hidden column shown as a fixed overlay through CSS.
        with gr.Column(visible=False, elem_id="doc-modal") as modal:
            with gr.Row():
                modal_title = gr.Markdown()
                close = gr.Button("Close", size="sm", scale=0)
            gr.Markdown("#### Retrieved chunk")
            modal_chunk = gr.Markdown(elem_id="doc-modal-chunk")
            gr.Markdown("#### Full document")
            modal_full = gr.Markdown(elem_id="doc-modal-full")

        gr.Markdown("## Retrieved documents")

        @gr.render(inputs=docs_state)
        def render_docs(docs: list[dict]):
            if not docs:
                gr.Markdown("*Ask a question to see the retrieved documents.*")
                return
            for doc in docs:
                button = gr.Button(
                    f"#{doc['rank']} · {doc['doc_type']} · {doc['source']}",
                    size="sm",
                    elem_classes="doc-button",
                )
                button.click(
                    lambda d=doc: open_modal(d),
                    inputs=None,
                    outputs=[modal_title, modal_chunk, modal_full, modal],
                )

        submit_args = dict(
            fn=respond,
            inputs=[question, chatbot],
            outputs=[question, chatbot, docs_state],
        )
        question.submit(**submit_args)
        send.click(**submit_args)
        clear.click(clear_chat, outputs=[chatbot, docs_state, modal])
        close.click(close_modal, outputs=modal)

    return demo


def main():
    build_app().launch(css=CSS)


if __name__ == "__main__":
    main()
