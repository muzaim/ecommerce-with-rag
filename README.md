# RAG Learning Project (E-Commerce SQL Views on TiDB)

A Python Retrieval-Augmented Generation (RAG) project backed by a normalized multi-table e-commerce database in TiDB Cloud. Instead of reading a flat CSV file, the pipeline joins relational e-commerce tables through SQL views, embeds the resulting records with `BAAI/bge-m3`, stores the vectors in TiDB, and answers questions from the terminal using a local Ollama model.

## How It Works

The project runs in three stages:

1. `seed_ecommerce.py` applies `schema.sql` directly to TiDB (no manual SQL import required) and populates 9 relational e-commerce tables with deterministic sample data, including 200 transactions across 6 months, matching payments and shipments, and 120 product reviews.
2. `knowledge_embed.py` queries 4 multi-table JOIN SQL views (`v_rag_product_catalog`, `v_rag_order_details`, `v_rag_sales_summary`, `v_rag_customer_summary`), formats each row into Indonesian narrative text, generates 1024-dimensional embeddings in batches using `BAAI/bge-m3`, upserts them into `documents` with deterministic `doc_id` and `source_view` provenance, and removes stale rows.
3. `chat_bot.py` takes a prompt from the terminal, checks for explicit order, SKU, or customer codes (`ORD-...`, `SKU-...`, `CUST-...`) for exact lookup, fills the remaining context slots via `vec_cosine_distance` in TiDB, and sends the source-attributed context to Ollama (`llama3:latest` by default).

## Database Schema and Views

Relational tables created by `schema.sql`:

- `categories`, `brands`, `products`
- `customers`
- `orders`, `order_items`, `payments`, `shipments`
- `product_reviews`
- `documents` (vector store with `doc_id`, `source_view`, `text`, and `VECTOR(1024)`)

RAG SQL views defined in `schema.sql`:

- `v_rag_product_catalog` - joins products, categories, brands, review ratings, and total sales per product
- `v_rag_order_details` - joins orders, customers, line items, payments, and shipment tracking
- `v_rag_sales_summary` - aggregates monthly orders, units sold, and revenue per category
- `v_rag_customer_summary` - aggregates order counts, total spend, and purchased categories per customer

## Prerequisites

- Python 3.10 or newer
- A TiDB Cloud database with vector search support
- Ollama running locally with a chat model pulled (default: `llama3:latest`)

Pull the default Ollama model if needed:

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
- `RAG_TOP_K` (`8`)

## Usage

1. Create the tables, SQL views, and 200 sample transactions in TiDB:

```bash
python seed_ecommerce.py
```

2. Embed all 4 SQL views into the `documents` vector table:

```bash
python knowledge_embed.py
```

3. Start the CLI chatbot:

```bash
python chat_bot.py
```

Example questions you can try:

- `Bagaimana detail pesanan ORD-2026-0142 dan status pengirimannya?`
- `Produk apa saja yang stoknya habis atau menipis?`
- `Bagaimana rekap penjualan kategori Laptop & Komputer di bulan Maret 2026?`
- `Berapa harga, spesifikasi, dan rating produk SKU-AUD-001?`
- `Ringkas riwayat belanja pelanggan CUST-001.`

Type `exit`, `quit`, or `q` (or press `Ctrl+C`) to close the session.

## Project Files

- `config.py` - loads and validates environment variables from `.env`
- `db.py` - creates TLS-verified TiDB connections and handles reconnects
- `schema.sql` - SQL DDL for the 9 e-commerce tables, `documents` vector table, and 4 RAG views
- `seed_ecommerce.py` - applies `schema.sql` and seeds 200 deterministic e-commerce transactions into TiDB
- `knowledge_embed.py` - reads the 4 SQL views, encodes texts in batches, upserts vectors, and prunes stale records
- `chat_bot.py` - terminal chatbot combining exact code lookup, TiDB vector search, and Ollama generation
- `requirements.txt` - Python package dependencies
- `.env.example` - template for required and optional environment variables

## Security Note

Keep `.env` local and never commit real database credentials. Only `.env.example` is tracked in Git.
