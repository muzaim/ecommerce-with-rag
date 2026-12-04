from datetime import date, datetime
from decimal import Decimal
import json
import sys
from typing import Any

import mysql.connector
from sentence_transformers import SentenceTransformer

from config import load_settings
from db import DBConnection, create_db_connection


UPSERT_SQL = """
INSERT INTO documents (doc_id, source_view, text, embedding)
VALUES (%s, %s, %s, %s)
ON DUPLICATE KEY UPDATE
    source_view = VALUES(source_view),
    text = VALUES(text),
    embedding = VALUES(embedding)
"""

MONTH_NAMES_ID = {
    "01": "Januari",
    "02": "Februari",
    "03": "Maret",
    "04": "April",
    "05": "Mei",
    "06": "Juni",
    "07": "Juli",
    "08": "Agustus",
    "09": "September",
    "10": "Oktober",
    "11": "November",
    "12": "Desember",
}


def format_idr(amount: int | float | Decimal | None) -> str:
    """Format a numeric amount as Indonesian Rupiah (e.g., Rp15.999.000)."""
    value = int(amount or 0)
    return f"Rp{value:,}".replace(",", ".")


def format_dt(value: datetime | date | str | None) -> str:
    """Format date/datetime values consistently for narrative text."""
    if value is None:
        return "-"
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    return str(value)


def format_month_label(sales_month: str) -> str:
    """Format YYYY-MM into both YYYY-MM and Indonesian month name for better recall."""
    parts = sales_month.split("-")
    if len(parts) == 2 and parts[1] in MONTH_NAMES_ID:
        return f"{MONTH_NAMES_ID[parts[1]]} {parts[0]} ({sales_month})"
    return sales_month


def format_product_row(row: dict[str, Any]) -> tuple[str, str, str]:
    stock = int(row["stock"])
    if stock == 0:
        stock_status = "stok habis"
    elif stock <= 5:
        stock_status = "stok menipis"
    else:
        stock_status = "stok tersedia"

    rating_text = (
        f"{row['avg_rating']}/5 dari {row['review_count']} ulasan"
        if int(row["review_count"]) > 0
        else "belum ada ulasan"
    )
    text = (
        f"Produk {row['product_name']} (SKU: {row['sku']}) termasuk kategori "
        f"{row['category_name']} ({row['category_code']}), merek {row['brand_name']} "
        f"asal {row['brand_country']} dengan garansi {row['warranty_months']} bulan. "
        f"Harga: {format_idr(row['price'])}. Stok saat ini: {stock} unit ({stock_status}). "
        f"Spesifikasi: {row['specs']}. Rating pelanggan: {rating_text}. "
        f"Total terjual: {int(row['total_units_sold'])} unit dengan total omzet "
        f"{format_idr(row['total_revenue'])}."
    )
    return (f"product:{row['sku']}", "v_rag_product_catalog", text)


def format_order_row(row: dict[str, Any]) -> tuple[str, str, str]:
    notes = row["notes"] or "tidak ada catatan"
    tracking = row["tracking_number"] or "belum ada resi"
    text = (
        f"Pesanan {row['order_code']} pada {format_dt(row['order_date'])} atas nama pelanggan "
        f"{row['customer_name']} ({row['customer_code']}, kota {row['customer_city']}, "
        f"tier {row['customer_tier']}). Status pesanan: {row['order_status']}. "
        f"Total belanja: {format_idr(row['total_amount'])} ({int(row['total_quantity'] or 0)} unit "
        f"dari {int(row['line_item_count'] or 0)} jenis item). "
        f"Rincian barang: {row['items_summary']}. "
        f"Pembayaran: metode {row['payment_method']}, status {row['payment_status']}, "
        f"dibayar pada {format_dt(row['paid_at'])}. "
        f"Pengiriman: kurir {row['courier']}, nomor resi {tracking}, "
        f"status kirim {row['shipping_status']}, dikirim {format_dt(row['shipped_at'])}, "
        f"diterima {format_dt(row['delivered_at'])}. Catatan pesanan: {notes}."
    )
    return (f"order:{row['order_code']}", "v_rag_order_details", text)


def format_sales_row(row: dict[str, Any]) -> tuple[str, str, str]:
    month_label = format_month_label(str(row["sales_month"]))
    text = (
        f"Rekap penjualan bulan {month_label} untuk kategori {row['category_name']} "
        f"({row['category_code']}): total {int(row['total_orders'])} pesanan "
        f"({int(row['completed_orders'])} selesai, {int(row['cancelled_orders'])} dibatalkan), "
        f"total {int(row['total_units_sold'])} unit terjual, "
        f"omzet kotor non-batal {format_idr(row['gross_revenue'])}, "
        f"dan omzet pesanan selesai {format_idr(row['completed_revenue'])}."
    )
    return (
        f"sales:{row['sales_month']}:{row['category_code']}",
        "v_rag_sales_summary",
        text,
    )


def format_customer_row(row: dict[str, Any]) -> tuple[str, str, str]:
    text = (
        f"Pelanggan {row['full_name']} ({row['customer_code']}) berasal dari kota {row['city']}, "
        f"tier {row['tier']}, bergabung sejak {format_dt(row['joined_at'])}. "
        f"Total pesanan: {int(row['total_orders'])} ({int(row['completed_orders'])} selesai, "
        f"{int(row['cancelled_orders'])} dibatalkan), total belanja non-batal "
        f"{format_idr(row['total_spent'])}, transaksi terakhir pada "
        f"{format_dt(row['last_order_date'])}. "
        f"Kategori yang pernah dibeli: {row['purchased_categories']}."
    )
    return (f"customer:{row['customer_code']}", "v_rag_customer_summary", text)


VIEW_LOADERS = (
    ("v_rag_product_catalog", "SELECT * FROM v_rag_product_catalog ORDER BY sku", format_product_row),
    ("v_rag_order_details", "SELECT * FROM v_rag_order_details ORDER BY order_code", format_order_row),
    (
        "v_rag_sales_summary",
        "SELECT * FROM v_rag_sales_summary ORDER BY sales_month, category_code",
        format_sales_row,
    ),
    (
        "v_rag_customer_summary",
        "SELECT * FROM v_rag_customer_summary ORDER BY customer_code",
        format_customer_row,
    ),
)


def load_view_documents(conn: DBConnection) -> list[tuple[str, str, str]]:
    """Query all e-commerce RAG SQL views and return (doc_id, source_view, narrative_text) tuples."""
    documents: list[tuple[str, str, str]] = []
    cursor = conn.cursor(dictionary=True)
    try:
        for view_name, query, formatter in VIEW_LOADERS:
            cursor.execute(query)
            rows = cursor.fetchall()
            for row in rows:
                documents.append(formatter(row))
            print(f"Loaded {len(rows)} row(s) from {view_name}.")
    finally:
        cursor.close()
    return documents


def ingest_knowledge() -> int:
    """Read e-commerce SQL views from TiDB, batch-encode them, upsert, and prune stale docs."""
    settings = load_settings()

    conn = create_db_connection(settings)
    cursor = None
    try:
        docs = load_view_documents(conn)
        if not docs:
            print("No rows found in e-commerce SQL views. Run seed_ecommerce.py first.")
            return 0

        print(f"Loading embedding model: {settings.embedding_model}")
        embedder = SentenceTransformer(settings.embedding_model)

        texts = [text for _, _, text in docs]
        print(f"Encoding {len(texts)} document(s) in batch...")
        embeddings = embedder.encode(texts, batch_size=32, show_progress_bar=False)

        payload = [
            (doc_id, source_view, text, json.dumps(vector.tolist()))
            for (doc_id, source_view, text), vector in zip(docs, embeddings)
        ]

        cursor = conn.cursor()
        cursor.executemany(UPSERT_SQL, payload)

        # Prune stale/legacy documents no longer present in the current SQL view snapshot
        current_ids = {doc_id for doc_id, _, _ in docs}
        cursor.execute("SELECT doc_id FROM documents")
        existing_ids = {row[0] for row in cursor.fetchall()}
        stale_ids = sorted(existing_ids - current_ids)
        if stale_ids:
            cursor.executemany(
                "DELETE FROM documents WHERE doc_id = %s",
                [(doc_id,) for doc_id in stale_ids],
            )
            print(f"Pruned {len(stale_ids)} stale/legacy document(s).")

        conn.commit()
        print(f"Upserted {len(payload)} document(s) into '{settings.db_name}.documents'.")
        return len(payload)
    except Exception:
        conn.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        conn.close()


def main() -> int:
    try:
        ingest_knowledge()
        return 0
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1
    except mysql.connector.Error as exc:
        print(f"Database error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
