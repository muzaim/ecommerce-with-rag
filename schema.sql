-- Schema for the RAG vector store in TiDB Cloud.
-- Embedding dimension 1024 matches BAAI/bge-m3.

CREATE TABLE IF NOT EXISTS documents (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    doc_id VARCHAR(64) NOT NULL,
    text TEXT NOT NULL,
    embedding VECTOR(1024) NOT NULL,
    UNIQUE KEY uq_documents_doc_id (doc_id)
);

-- Migration note for an existing table created before doc_id was introduced:
-- If your existing `documents` table only contains rows generated from
-- data_knowledge.csv, the cleanest upgrade path is to recreate it and re-run
-- `python knowledge_embed.py`:
--
--   DROP TABLE IF EXISTS documents;
--   -- Then execute the CREATE TABLE statement above.
