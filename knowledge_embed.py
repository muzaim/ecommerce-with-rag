import hashlib
import json
import sys

import mysql.connector
import pandas as pd
from sentence_transformers import SentenceTransformer

from config import load_settings
from db import create_db_connection


UPSERT_SQL = """
INSERT INTO documents (doc_id, text, embedding)
VALUES (%s, %s, %s)
ON DUPLICATE KEY UPDATE
    text = VALUES(text),
    embedding = VALUES(embedding)
"""


def compute_doc_id(question: str) -> str:
    """Compute a deterministic SHA-256 document ID from the normalized question."""
    normalized = question.strip().lower()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def load_knowledge_rows(csv_path: str) -> list[tuple[str, str]]:
    """Read Q&A rows from CSV and return deduplicated (doc_id, combined_text) pairs."""
    df = pd.read_csv(csv_path)
    required_columns = {"question", "answer"}
    missing_columns = required_columns - set(df.columns)
    if missing_columns:
        missing_str = ", ".join(sorted(missing_columns))
        raise ValueError(f"CSV file '{csv_path}' is missing required column(s): {missing_str}")

    records_by_id: dict[str, str] = {}
    for _, row in df.iterrows():
        question = str(row["question"]).strip()
        answer = str(row["answer"]).strip()
        if not question or not answer:
            continue
        doc_id = compute_doc_id(question)
        records_by_id[doc_id] = f"{question} {answer}"

    return list(records_by_id.items())


def ingest_knowledge() -> int:
    """Encode knowledge CSV rows in batch and upsert them into TiDB."""
    settings = load_settings()
    rows = load_knowledge_rows(settings.knowledge_csv_path)
    if not rows:
        print("No valid rows found to ingest.")
        return 0

    print(f"Loading embedding model: {settings.embedding_model}")
    embedder = SentenceTransformer(settings.embedding_model)

    doc_ids = [doc_id for doc_id, _ in rows]
    texts = [text for _, text in rows]

    print(f"Encoding {len(texts)} document(s) in batch...")
    embeddings = embedder.encode(texts, batch_size=32, show_progress_bar=False)
    payload = [
        (doc_id, text, json.dumps(vector.tolist()))
        for doc_id, text, vector in zip(doc_ids, texts, embeddings)
    ]

    conn = None
    cursor = None
    try:
        conn = create_db_connection(settings)
        cursor = conn.cursor()
        cursor.executemany(UPSERT_SQL, payload)
        conn.commit()
        print(f"Upserted {len(payload)} document(s) into '{settings.db_name}.documents'.")
        return len(payload)
    except Exception:
        if conn is not None:
            conn.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


def main() -> int:
    try:
        ingest_knowledge()
        return 0
    except ValueError as exc:
        print(f"Configuration or data error: {exc}", file=sys.stderr)
        return 1
    except FileNotFoundError as exc:
        print(f"File not found: {exc}", file=sys.stderr)
        return 1
    except mysql.connector.Error as exc:
        print(f"Database error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
