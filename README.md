# RAG Learning Project

A small Retrieval-Augmented Generation (RAG) prototype written in Python. It embeds a local CSV knowledge base with `BAAI/bge-m3`, stores the vectors in TiDB Cloud, and answers questions from the terminal using a local Ollama model.

## How It Works

The project is split into two scripts:

1. `knowledge_embed.py` reads question-and-answer pairs from `data_knowledge.csv`, generates 1024-dimensional embeddings in batches using `BAAI/bge-m3`, and upserts them into the `documents` table in TiDB. Each row gets a deterministic SHA-256 `doc_id` derived from the normalized question, so running the script again updates existing records instead of inserting duplicates.
2. `chat_bot.py` takes a prompt from the terminal, embeds it with the same model, fetches the top 5 nearest records from TiDB using `vec_cosine_distance`, and sends those records as context to Ollama (`llama3:latest` by default) to produce the final answer.

## Prerequisites

- Python 3.10 or newer
- A TiDB Cloud database with vector search support
- Ollama running locally with a chat model pulled (default: `llama3:latest`)

Pull the default Ollama model if you do not have it yet:

```bash
ollama pull llama3:latest
```

## Setup

1. Create and activate a virtual environment, then install dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. Create a `.env` file from the template and fill in your TiDB Cloud credentials:

```bash
cp .env.example .env
```

Required variables:

- `DB_HOST`
- `DB_USER`
- `DB_PASSWORD`
- `DB_NAME`

Optional variables (with defaults):

- `DB_PORT` (`4000`)
- `DB_SSL_CA` (empty by default, falls back to `certifi` CA bundle)
- `OLLAMA_HOST` (`http://127.0.0.1:11434`)
- `OLLAMA_MODEL` (`llama3:latest`)
- `EMBEDDING_MODEL` (`BAAI/bge-m3`)
- `KNOWLEDGE_CSV_PATH` (`data_knowledge.csv`)

3. Create the `documents` table in your TiDB database using `schema.sql`. If you already have an older `documents` table without `doc_id`, see the migration comment inside `schema.sql`.

## Usage

Load or refresh the knowledge base in TiDB:

```bash
python knowledge_embed.py
```

Start the CLI chatbot:

```bash
python chat_bot.py
```

Type `exit`, `quit`, or `q` (or press `Ctrl+C`) to close the session.

## Project Files

- `config.py` - loads and validates environment variables from `.env`
- `db.py` - creates TLS-verified TiDB connections and handles reconnects
- `schema.sql` - SQL definition for the `documents` table
- `data_knowledge.csv` - sample Indonesian Q&A dataset (25 rows)
- `knowledge_embed.py` - batch embedding and idempotent upsert script
- `chat_bot.py` - terminal chatbot using TiDB vector search and Ollama
- `requirements.txt` - Python package dependencies
- `.env.example` - template for required and optional environment variables

## Security Note

Keep your `.env` file local and never commit real database credentials. Only `.env.example` is tracked in Git.
