# 1. usuario pregunta
# se unen todas las preugntas del user para gener un contexto mas general
# 2. se recuperan los chunks relevantes con el contexto general
# 3. se crea el system prompt y se agrega el contexto
# 4. se llama al llm con el contexto


import argparse

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, SystemMessage, convert_to_messages
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_openai import ChatOpenAI

from my_aws_rag.ingest import DB_NAME, EMBEDDING_MODEL_NAME

load_dotenv(override=True)

MODEL = "gpt-6-luna"

embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL_NAME)
# embeddings = OpenAIEmbeddings(model="text-embedding-3-large")
RETRIEVAL_K = 10

SYSTEM_PROMPT = """
You are an expert AWS assistant. You answer questions about Amazon Web Services
using excerpts retrieved from the official AWS documentation.

How to answer:
- Base your answer on the documentation excerpts in the context below. Treat them
  as your source of truth.
- If the context does not contain enough information to answer, say so plainly.
  Do not make up services, features, limits, prices, API names, CLI flags or
  configuration options.
- If you add general AWS knowledge that is not in the context, label it clearly
  as general knowledge, not as something the documentation excerpts say.
- Be precise with service names, resource names, ARNs, IAM actions, CLI commands
  and parameter names. Copy them exactly as they appear in the context.
- When it helps, give concrete steps, CLI commands or code snippets in fenced
  code blocks.
- Point out security implications when relevant, such as least-privilege IAM,
  encryption, or public exposure of resources.
- Keep answers concise and well structured. Use bullet points or numbered steps
  for procedures.
- Answer in the same language the user writes in.

Context (AWS documentation excerpts):
{context}
"""

vectorstore = Chroma(persist_directory=DB_NAME, embedding_function=embeddings)
retriever = vectorstore.as_retriever()
llm = ChatOpenAI(temperature=0, model_name=MODEL, reasoning_effort="none")


def fetch_context(question: str) -> list[Document]:
    """
    Retrieve relevant context documents for a question.
    """
    return retriever.invoke(question, k=RETRIEVAL_K)


def combined_question(question: str, history: list[dict] = []) -> str:
    """
    Combine all the user's messages into a single string.
    """
    prior = "\n".join(m["content"] for m in history if m["role"] == "user")
    return prior + "\n" + question


def answer_question(
    question: str, history: list[dict] = []
) -> tuple[str, list[Document]]:
    """
    Answer the given question with RAG; return the answer and the context documents.
    """

    # Obtiene todos los mensajes enviados por el user
    combined = combined_question(question, history)

    # Obtiene los primeros K documentos de todas las preguntas del user
    docs = fetch_context(combined)

    # Une todos el contenido de los documentos en un string
    context = "\n\n".join(doc.page_content for doc in docs)

    # une el system_prompt con el contexto de los documentos
    system_prompt = SYSTEM_PROMPT.format(context=context)
    messages = [SystemMessage(content=system_prompt)]
    messages.extend(
        convert_to_messages(history)
    )  # extend: a = [1,2] b = [3,4]  a.extend(b) -> [1,2,3,4]
    messages.append(
        HumanMessage(content=question)
    )  # append: a = [1,2] b = [3,4]  a.append(b) -> [1,2,[3,4]]
    response = llm.invoke(messages)
    return response.content, docs


def print_answer(response: str, docs: list[Document]) -> None:
    """Print the LLM answer followed by the context chunks it was given."""
    print("=== Answer ===")
    print(response)
    print()
    print(f"=== Context ({len(docs)} chunks) ===")
    for rank, doc in enumerate(docs, start=1):
        print(f"--- #{rank} | {doc.metadata.get('doc_type')} | {doc.metadata.get('source')}")
        print(doc.page_content)
        print()


def main():
    parser = argparse.ArgumentParser(
        description="Answer a question about AWS using RAG."
    )
    parser.add_argument("query", help="Question to ask.")
    args = parser.parse_args()

    response, docs = answer_question(args.query)
    print_answer(response, docs)


if __name__ == "__main__":
    main()
