import json
import re
import sys

import httpx
import mysql.connector
import ollama
from sentence_transformers import SentenceTransformer

from config import load_settings
from db import DBConnection, create_db_connection, ensure_connection


VECTOR_SEARCH_SQL = """
SELECT doc_id, source_view, text, vec_cosine_distance(embedding, %s) AS distance
FROM documents
ORDER BY distance ASC
LIMIT %s
"""

ORDER_CODE_RE = re.compile(r"\bORD-\d{4}-\d+\b", re.IGNORECASE)
SKU_CODE_RE = re.compile(r"\bSKU-[A-Z0-9]+-\d+\b", re.IGNORECASE)
CUSTOMER_CODE_RE = re.compile(r"\bCUST-\d+\b", re.IGNORECASE)


def extract_exact_doc_ids(query: str) -> list[str]:
    """Extract deterministic doc_id keys for explicit ORD/SKU/CUST codes in a query."""
    candidates: list[str] = []
    seen: set[str] = set()

    for prefix, pattern in (
        ("order", ORDER_CODE_RE),
        ("product", SKU_CODE_RE),
        ("customer", CUSTOMER_CODE_RE),
    ):
        for match in pattern.findall(query):
            doc_id = f"{prefix}:{match.upper()}"
            if doc_id not in seen:
                seen.add(doc_id)
                candidates.append(doc_id)

    return candidates


def fetch_exact_documents(
    database: DBConnection,
    doc_ids: list[str],
) -> list[dict[str, object]]:
    """Fetch exact document rows matching the given deterministic doc_ids."""
    if not doc_ids:
        return []

    placeholders = ", ".join(["%s"] * len(doc_ids))
    sql = f"SELECT doc_id, source_view, text FROM documents WHERE doc_id IN ({placeholders})"

    cursor = database.cursor()
    try:
        cursor.execute(sql, tuple(doc_ids))
        rows = cursor.fetchall()
    finally:
        cursor.close()

    by_id = {
        doc_id: {
            "doc_id": doc_id,
            "source_view": source_view,
            "text": text,
            "distance": 0.0,
        }
        for doc_id, source_view, text in rows
    }
    return [by_id[doc_id] for doc_id in doc_ids if doc_id in by_id]


def search_document(
    database: DBConnection,
    embedder: SentenceTransformer,
    query: str,
    k_top: int = 8,
) -> list[dict[str, object]]:
    """Combine exact ORD/SKU/CUST lookup with TiDB cosine distance search."""
    ensure_connection(database)

    exact_ids = extract_exact_doc_ids(query)
    exact_docs = fetch_exact_documents(database, exact_ids)
    results: list[dict[str, object]] = list(exact_docs[:k_top])
    seen_ids = {str(doc["doc_id"]) for doc in results}

    if len(results) >= k_top:
        return results

    query_embedding = json.dumps(embedder.encode(query).tolist())
    fetch_limit = k_top + len(seen_ids)

    cursor = database.cursor()
    try:
        cursor.execute(VECTOR_SEARCH_SQL, (query_embedding, fetch_limit))
        rows = cursor.fetchall()
    finally:
        cursor.close()

    for doc_id, source_view, text, distance in rows:
        if doc_id in seen_ids:
            continue
        seen_ids.add(doc_id)
        results.append(
            {
                "doc_id": doc_id,
                "source_view": source_view,
                "text": text,
                "distance": distance,
            }
        )
        if len(results) >= k_top:
            break

    return results


def response_query(
    database: DBConnection,
    embedder: SentenceTransformer,
    llm_agent: ollama.Client,
    model: str,
    query: str,
    k_top: int = 8,
) -> str:
    """Retrieve source-attributed e-commerce context from TiDB and generate an answer."""
    retrieved_docs = search_document(database, embedder, query, k_top=k_top)
    context = "\n".join(
        f"[Sumber: {doc['source_view']}] {doc['text']}" for doc in retrieved_docs
    )

    prompt = (
        "Kamu adalah asisten data e-commerce internal. Jawab pertanyaan pengguna hanya "
        "berdasarkan konteks berikut.\n"
        "Jika informasi yang ditanyakan tidak ada di konteks, katakan secara jujur bahwa "
        "data tersebut tidak ditemukan di konteks.\n"
        "Sertakan angka, kode pesanan, SKU, atau status secara akurat sesuai konteks "
        "tanpa mengarang.\n\n"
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

    print("E-commerce RAG chatbot started. Type 'exit', 'quit', or 'q' to stop.")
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
                    k_top=settings.rag_top_k,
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
