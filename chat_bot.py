import json
import sys

import httpx
import mysql.connector
import ollama
from sentence_transformers import SentenceTransformer

from config import load_settings
from db import DBConnection, create_db_connection, ensure_connection


SEARCH_SQL = """
SELECT text, vec_cosine_distance(embedding, %s) AS distance
FROM documents
ORDER BY distance ASC
LIMIT %s
"""


def search_document(
    database: DBConnection,
    embedder: SentenceTransformer,
    query: str,
    k_top: int = 5,
) -> list[dict[str, object]]:
    """Find top-k most similar documents in TiDB using cosine distance."""
    ensure_connection(database)

    query_embedding = json.dumps(embedder.encode(query).tolist())
    cursor = database.cursor()
    try:
        cursor.execute(SEARCH_SQL, (query_embedding, k_top))
        rows = cursor.fetchall()
    finally:
        cursor.close()

    return [{"text": text, "distance": distance} for text, distance in rows]


def response_query(
    database: DBConnection,
    embedder: SentenceTransformer,
    llm_agent: ollama.Client,
    model: str,
    query: str,
    k_top: int = 5,
) -> str:
    """Retrieve relevant context from TiDB and generate an answer via Ollama."""
    retrieved_docs = search_document(database, embedder, query, k_top=k_top)
    context = "\n".join(str(doc["text"]) for doc in retrieved_docs)

    prompt = (
        "Jawab pertanyaan pengguna hanya berdasarkan konteks berikut.\n"
        "Jika jawabannya tidak ada di konteks, katakan bahwa kamu tidak tahu.\n\n"
        f"Konteks:\n{context}\n\n"
        f"Pertanyaan: {query}"
    )

    response = llm_agent.chat(
        model=model,
        messages=[{"role": "user", "content": prompt}],
    )
    return response["message"]["content"]


def main() -> int:
    try:
        settings = load_settings()
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1

    try:
        db = create_db_connection(settings)
    except mysql.connector.Error as exc:
        print(f"Failed to connect to database ({settings.db_host}): {exc}", file=sys.stderr)
        return 1

    llm_agent = ollama.Client(host=settings.ollama_host)
    embedder = SentenceTransformer(settings.embedding_model)

    print("Chatbot started. Type 'exit', 'quit', or 'q' to stop.")
    try:
        while True:
            try:
                query_text = input("Prompt: ").strip()
            except (KeyboardInterrupt, EOFError):
                print("\nClosing chatbot...")
                break

            if not query_text:
                continue

            if query_text.lower() in {"exit", "quit", "q"}:
                print("Closing chatbot...")
                break

            try:
                answer = response_query(
                    database=db,
                    embedder=embedder,
                    llm_agent=llm_agent,
                    model=settings.ollama_model,
                    query=query_text,
                )
                print(f"Chatbot: {answer}")
            except mysql.connector.Error as exc:
                print(f"Database error while searching documents: {exc}", file=sys.stderr)
            except (ollama.ResponseError, httpx.HTTPError, ConnectionError, OSError) as exc:
                print(
                    f"Could not reach Ollama at {settings.ollama_host} "
                    f"(model '{settings.ollama_model}'): {exc}",
                    file=sys.stderr,
                )
    finally:
        db.close()
        print("Chatbot stopped.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
