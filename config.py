from dataclasses import dataclass
import os
from pathlib import Path

import certifi
from dotenv import load_dotenv


REQUIRED_ENV_VARS = ("DB_HOST", "DB_USER", "DB_PASSWORD", "DB_NAME")


@dataclass(frozen=True)
class Settings:
    db_host: str
    db_port: int
    db_user: str
    db_password: str
    db_name: str
    db_ssl_ca: str
    ollama_host: str
    ollama_model: str
    embedding_model: str
    rag_top_k: int


def load_settings(env_file: str | Path | None = None) -> Settings:
    """Load runtime settings from process environment and optional .env file."""
    if env_file is None:
        load_dotenv(override=False)
    else:
        load_dotenv(dotenv_path=env_file, override=False)

    missing = [var for var in REQUIRED_ENV_VARS if not os.getenv(var, "").strip()]
    if missing:
        missing_list = ", ".join(missing)
        raise ValueError(
            f"Missing required environment variable(s): {missing_list}. "
            "Set them in your shell environment or in a local .env file (see .env.example)."
        )

    raw_port = os.getenv("DB_PORT", "4000").strip() or "4000"
    try:
        db_port = int(raw_port)
    except ValueError as exc:
        raise ValueError(f"Invalid DB_PORT value '{raw_port}': must be an integer.") from exc

    raw_top_k = os.getenv("RAG_TOP_K", "8").strip() or "8"
    try:
        rag_top_k = int(raw_top_k)
    except ValueError as exc:
        raise ValueError(f"Invalid RAG_TOP_K value '{raw_top_k}': must be a positive integer.") from exc
    if rag_top_k < 1:
        raise ValueError(f"Invalid RAG_TOP_K value '{raw_top_k}': must be >= 1.")

    ssl_ca = os.getenv("DB_SSL_CA", "").strip() or certifi.where()

    return Settings(
        db_host=os.environ["DB_HOST"].strip(),
        db_port=db_port,
        db_user=os.environ["DB_USER"].strip(),
        db_password=os.environ["DB_PASSWORD"].strip(),
        db_name=os.environ["DB_NAME"].strip(),
        db_ssl_ca=ssl_ca,
        ollama_host=os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434").strip()
        or "http://127.0.0.1:11434",
        ollama_model=os.getenv("OLLAMA_MODEL", "llama3:latest").strip()
        or "llama3:latest",
        embedding_model=os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3").strip()
        or "BAAI/bge-m3",
        rag_top_k=rag_top_k,
    )
