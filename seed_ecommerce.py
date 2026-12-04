from datetime import date, datetime, timedelta
from pathlib import Path
import random
import sys

import mysql.connector

from config import load_settings
from db import DBConnection, create_db_connection


SCHEMA_PATH = Path(__file__).with_name("schema.sql")
SEED_VALUE = 42
TOTAL_ORDERS = 200

CATEGORIES = [
    ("LPT", "Laptop & Komputer", "Laptop kerja, ultrabook, mini PC, dan monitor produktivitas."),
    ("SMP", "Smartphone & Tablet", "Smartphone flagship, kelas menengah, dan tablet kerja."),
    ("AUD", "Audio & Headphone", "Headphone ANC, TWS, speaker portabel, dan mikrofon."),
    ("ACC", "Aksesoris Komputer", "Mouse ergonomis, keyboard mekanikal, hub USB-C, dan charger."),
    ("HOM", "Perangkat Rumah Pintar", "Air purifier, robot vacuum, lampu pintar, dan kamera keamanan."),
    ("GAM", "Peralatan Gaming", "Mouse gaming, headset gaming, monitor refresh rate tinggi, dan controller."),
]

BRANDS = [
    ("Asus", "Taiwan", 24),
    ("Lenovo", "China", 24),
    ("Apple", "Amerika Serikat", 12),
    ("Samsung", "Korea Selatan", 12),
    ("Sony", "Jepang", 12),
    ("Logitech", "Swiss", 24),
    ("Xiaomi", "China", 12),
    ("Anker", "China", 18),
    ("Philips", "Belanda", 24),
    ("Keychron", "Hong Kong", 12),
]

# (sku, name, category_code, brand_name, price_idr, stock, specs)
PRODUCTS = [
    ("SKU-LPT-001", "Asus Zenbook 14 OLED", "LPT", "Asus", 15999000, 18, "Intel Core Ultra 5, RAM 16GB, SSD 512GB, layar 14 inci OLED 2.8K, berat 1.2 kg"),
    ("SKU-LPT-002", "Lenovo ThinkPad X1 Carbon Gen 12", "LPT", "Lenovo", 24500000, 9, "Intel Core Ultra 7, RAM 32GB, SSD 1TB, layar 14 inci IPS matte, bodi karbon"),
    ("SKU-LPT-003", "Apple MacBook Air M3 13", "LPT", "Apple", 18499000, 14, "Chip Apple M3, RAM 16GB, SSD 512GB, baterai hingga 18 jam, fanless"),
    ("SKU-LPT-004", "Lenovo IdeaPad Slim 5", "LPT", "Lenovo", 10499000, 32, "AMD Ryzen 7 7730U, RAM 16GB, SSD 512GB, layar 14 inci FHD IPS"),
    ("SKU-LPT-005", "Asus ProArt Display 27 4K", "LPT", "Asus", 7850000, 3, "Monitor 27 inci 4K UHD IPS, 99% sRGB, USB-C 65W Power Delivery"),
    ("SKU-SMP-001", "Samsung Galaxy S24 Ultra", "SMP", "Samsung", 19999000, 15, "Layar 6.8 inci AMOLED 120Hz, RAM 12GB, memori 256GB, kamera 200MP, S-Pen"),
    ("SKU-SMP-002", "Apple iPhone 15 Pro 256GB", "SMP", "Apple", 21499000, 11, "Chip A17 Pro, rangka titanium, kamera utama 48MP, port USB-C"),
    ("SKU-SMP-003", "Xiaomi 14T Pro", "SMP", "Xiaomi", 8999000, 27, "Dimensity 9300+, RAM 12GB, memori 512GB, lensa Leica, fast charging 120W"),
    ("SKU-SMP-004", "Samsung Galaxy Tab S9 FE", "SMP", "Samsung", 6499000, 22, "Layar 10.9 inci 90Hz, IP68 tahan air, termasuk S-Pen, memori 128GB"),
    ("SKU-SMP-005", "Xiaomi Pad 6 Pro", "SMP", "Xiaomi", 5499000, 0, "Layar 11 inci 144Hz WQHD+, RAM 8GB, memori 256GB, quad speaker Dolby Atmos"),
    ("SKU-AUD-001", "Sony WH-1000XM5", "AUD", "Sony", 5299000, 21, "Headphone over-ear ANC flagship, baterai 30 jam, multipoint Bluetooth, LDAC"),
    ("SKU-AUD-002", "Apple AirPods Pro Gen 2 USB-C", "AUD", "Apple", 3999000, 29, "TWS dengan Active Noise Cancellation, chip H2, Adaptive Audio, IP54"),
    ("SKU-AUD-003", "Sony WF-1000XM5", "AUD", "Sony", 4199000, 16, "TWS ANC ringkas, driver 8.4mm, baterai 8 jam plus 16 jam casing"),
    ("SKU-AUD-004", "Anker Soundcore Motion X600", "AUD", "Anker", 2650000, 19, "Speaker Bluetooth spatial audio 50W, Hi-Res Wireless, IPX7 tahan air"),
    ("SKU-AUD-005", "Anker Soundcore Space Q45", "AUD", "Anker", 2150000, 34, "Headphone over-ear ANC adaptif, baterai hingga 50 jam, dukungan LDAC"),
    ("SKU-ACC-001", "Logitech MX Master 3S", "ACC", "Logitech", 1650000, 45, "Mouse nirkabel ergonomis, sensor 8000 DPI, klik senyap, scroll MagSpeed"),
    ("SKU-ACC-002", "Keychron K2 Pro QMK/VIA", "ACC", "Keychron", 1890000, 26, "Keyboard mekanikal 75% hot-swappable, Bluetooth dan kabel, keycaps PBT"),
    ("SKU-ACC-003", "Anker Prime 100W GaN Charger", "ACC", "Anker", 1190000, 52, "Adaptor GaN 3 port (2 USB-C, 1 USB-A), output maksimal 100W, colokan lipat"),
    ("SKU-ACC-004", "Logitech Brio 500 Webcam", "ACC", "Logitech", 2050000, 4, "Webcam 1080p Full HD, auto light correction, dual mic noise reduction"),
    ("SKU-ACC-005", "Keychron Q1 Max Wireless", "ACC", "Keychron", 3290000, 12, "Keyboard mekanikal bodi aluminium CNC, 2.4GHz dan Bluetooth, gasket mount"),
    ("SKU-HOM-001", "Philips Air Purifier Series 2000i", "HOM", "Philips", 4890000, 14, "Filter HEPA NanoProtect, jangkauan ruang hingga 79 m2, kontrol aplikasi"),
    ("SKU-HOM-002", "Xiaomi Robot Vacuum X20+", "HOM", "Xiaomi", 6999000, 10, "Daya hisap 6000Pa, pel otomatis dengan stasiun cuci dan pengering"),
    ("SKU-HOM-003", "Philips Hue Starter Kit E27", "HOM", "Philips", 2450000, 24, "3 lampu pintar RGBW 16 juta warna plus Hue Bridge, dukungan Matter"),
    ("SKU-HOM-004", "Xiaomi Smart Camera C400", "HOM", "Xiaomi", 649000, 60, "Kamera CCTV indoor 2.5K, rotasi 360 derajat, deteksi manusia AI"),
    ("SKU-HOM-005", "Philips Smart Coffee Maker HD7900", "HOM", "Philips", 3150000, 2, "Mesin kopi otomatis dengan timer aplikasi, kapasitas 1.2 liter"),
    ("SKU-GAM-001", "Logitech G Pro X Superlight 2", "GAM", "Logitech", 2399000, 23, "Mouse gaming nirkabel 60 gram, sensor HERO 2 32K DPI, switch hybrid"),
    ("SKU-GAM-002", "Asus ROG Strix XG27ACS 27", "GAM", "Asus", 5199000, 13, "Monitor gaming 27 inci QHD 180Hz, 1ms Fast IPS, G-Sync compatible"),
    ("SKU-GAM-003", "Sony DualSense Edge Controller", "GAM", "Sony", 3399000, 0, "Controller pro PS5 dan PC, tombol belakang modular, profil stik kustom"),
    ("SKU-GAM-004", "Logitech G733 Lightspeed Headset", "GAM", "Logitech", 1990000, 28, "Headset gaming nirkabel ringan 278 gram, RGB depan, mic Blue VO!CE"),
    ("SKU-GAM-005", "Lenovo Legion Go Handheld", "GAM", "Lenovo", 12999000, 7, "Handheld gaming Windows, AMD Ryzen Z1 Extreme, layar 8.8 inci QHD+ 144Hz"),
]

CUSTOMERS = [
    ("CUST-001", "Andi Pratama", "andi.pratama@example.com", "Jakarta", "Platinum", date(2024, 2, 14)),
    ("CUST-002", "Siti Rahmawati", "siti.rahmawati@example.com", "Bandung", "Gold", date(2024, 3, 21)),
    ("CUST-003", "Budi Santoso", "budi.santoso@example.com", "Surabaya", "Platinum", date(2024, 1, 9)),
    ("CUST-004", "Dewi Lestari", "dewi.lestari@example.com", "Yogyakarta", "Gold", date(2024, 5, 18)),
    ("CUST-005", "Rizky Hidayat", "rizky.hidayat@example.com", "Medan", "Regular", date(2024, 6, 3)),
    ("CUST-006", "Nadia Kusuma", "nadia.kusuma@example.com", "Jakarta", "Platinum", date(2024, 4, 11)),
    ("CUST-007", "Fajar Nugroho", "fajar.nugroho@example.com", "Semarang", "Gold", date(2024, 7, 25)),
    ("CUST-008", "Putri Wulandari", "putri.wulandari@example.com", "Denpasar", "Regular", date(2024, 8, 12)),
    ("CUST-009", "Hendra Wijaya", "hendra.wijaya@example.com", "Surabaya", "Gold", date(2024, 2, 28)),
    ("CUST-010", "Rina Kartika", "rina.kartika@example.com", "Bandung", "Regular", date(2024, 9, 4)),
    ("CUST-011", "Dimas Saputra", "dimas.saputra@example.com", "Jakarta", "Gold", date(2024, 3, 15)),
    ("CUST-012", "Ayu Permata", "ayu.permata@example.com", "Makassar", "Regular", date(2024, 10, 19)),
    ("CUST-013", "Yoga Mahendra", "yoga.mahendra@example.com", "Denpasar", "Platinum", date(2024, 1, 27)),
    ("CUST-014", "Lestari Handayani", "lestari.handayani@example.com", "Yogyakarta", "Gold", date(2024, 6, 30)),
    ("CUST-015", "Arif Budiman", "arif.budiman@example.com", "Semarang", "Regular", date(2024, 11, 7)),
    ("CUST-016", "Intan Puspita", "intan.puspita@example.com", "Jakarta", "Gold", date(2024, 5, 2)),
    ("CUST-017", "Bagas Ramadhan", "bagas.ramadhan@example.com", "Bandung", "Platinum", date(2024, 4, 22)),
    ("CUST-018", "Maya Sari", "maya.sari@example.com", "Surabaya", "Regular", date(2024, 12, 1)),
    ("CUST-019", "Taufik Akbar", "taufik.akbar@example.com", "Medan", "Gold", date(2024, 7, 9)),
    ("CUST-020", "Citra Anggraini", "citra.anggraini@example.com", "Jakarta", "Regular", date(2025, 1, 14)),
    ("CUST-021", "Eko Prasetyo", "eko.prasetyo@example.com", "Semarang", "Gold", date(2024, 8, 29)),
    ("CUST-022", "Wulan Oktaviani", "wulan.oktaviani@example.com", "Bandung", "Regular", date(2025, 2, 10)),
    ("CUST-023", "Galih Setiawan", "galih.setiawan@example.com", "Yogyakarta", "Platinum", date(2024, 3, 6)),
    ("CUST-024", "Fitri Nuraini", "fitri.nuraini@example.com", "Makassar", "Gold", date(2024, 9, 17)),
    ("CUST-025", "Bayu Kurniawan", "bayu.kurniawan@example.com", "Surabaya", "Regular", date(2025, 3, 5)),
    ("CUST-026", "Dina Melati", "dina.melati@example.com", "Jakarta", "Gold", date(2024, 10, 2)),
    ("CUST-027", "Reza Pahlevi", "reza.pahlevi@example.com", "Medan", "Regular", date(2025, 4, 18)),
    ("CUST-028", "Anisa Fadhilah", "anisa.fadhilah@example.com", "Bandung", "Gold", date(2024, 11, 20)),
    ("CUST-029", "Ilham Maulana", "ilham.maulana@example.com", "Denpasar", "Regular", date(2025, 5, 11)),
    ("CUST-030", "Salsa Azzahra", "salsa.azzahra@example.com", "Jakarta", "Platinum", date(2024, 2, 5)),
    ("CUST-031", "Wahyu Firmansyah", "wahyu.firmansyah@example.com", "Surabaya", "Gold", date(2024, 6, 14)),
    ("CUST-032", "Tiara Safitri", "tiara.safitri@example.com", "Yogyakarta", "Regular", date(2025, 6, 22)),
    ("CUST-033", "Rama Aditya", "rama.aditya@example.com", "Semarang", "Regular", date(2025, 7, 8)),
    ("CUST-034", "Novi Indriani", "novi.indriani@example.com", "Makassar", "Gold", date(2024, 12, 16)),
    ("CUST-035", "Kevin Gunawan", "kevin.gunawan@example.com", "Jakarta", "Platinum", date(2024, 5, 27)),
    ("CUST-036", "Ratna Dewi", "ratna.dewi@example.com", "Bandung", "Regular", date(2025, 8, 3)),
    ("CUST-037", "Agung Wibowo", "agung.wibowo@example.com", "Surabaya", "Gold", date(2024, 8, 19)),
    ("CUST-038", "Melisa Tan", "melisa.tan@example.com", "Medan", "Platinum", date(2024, 4, 4)),
    ("CUST-039", "Fikri Hakim", "fikri.hakim@example.com", "Denpasar", "Regular", date(2025, 9, 15)),
    ("CUST-040", "Laila Khasanah", "laila.khasanah@example.com", "Yogyakarta", "Gold", date(2024, 10, 28)),
]

PAYMENT_METHODS = [
    "Virtual Account BCA",
    "Virtual Account Mandiri",
    "QRIS",
    "Kartu Kredit",
    "Transfer Bank",
    "COD",
]

COURIERS = [
    ("JNE", "JNE"),
    ("J&T Express", "JNT"),
    ("SiCepat", "SCP"),
    ("AnterAja", "ANT"),
]

ORDER_NOTES = [
    "Tolong packing kayu dan bubble wrap tebal.",
    "Kirim di jam kerja 09.00-17.00.",
    "Mohon sertakan kartu garansi resmi.",
    "Titip di resepsionis kantor jika tidak ada di tempat.",
    "Pastikan segel pabrik masih utuh.",
    None,
    None,
    None,
]

REVIEW_COMMENTS = {
    5: [
        "Barang original, pengiriman cepat, dan packing sangat aman.",
        "Kualitas mantap sesuai spesifikasi, sangat puas belanja di sini.",
        "Performa sangat lancar untuk kerja harian, penjual responsif.",
        "Build quality solid dan fitur berfungsi sempurna tanpa kendala.",
    ],
    4: [
        "Produk bagus dan sesuai deskripsi, pengiriman sedikit terlambat satu hari.",
        "Kualitas sangat oke di kelas harganya, dus luar sedikit penyok tapi isi aman.",
        "Fungsi normal semua, panduan pengaturan mudah diikuti.",
    ],
    3: [
        "Produk standar sesuai harga, baterai sedikit lebih boros dari ekspektasi.",
        "Barang berfungsi baik, namun proses konfirmasi pengiriman agak lama.",
    ],
    2: [
        "Pengiriman cukup lama dan kemasan kurang rapi, untung unit masih normal.",
    ],
}


def parse_sql_statements(schema_path: Path) -> list[str]:
    """Split a SQL file into individual executable statements, respecting quoted strings."""
    raw_lines = [
        line for line in schema_path.read_text(encoding="utf-8").splitlines()
        if not line.strip().startswith("--")
    ]
    sql_text = "\n".join(raw_lines)

    statements: list[str] = []
    current: list[str] = []
    in_single_quote = False
    i = 0
    while i < len(sql_text):
        ch = sql_text[i]
        if ch == "'" and not in_single_quote:
            in_single_quote = True
            current.append(ch)
        elif ch == "'" and in_single_quote:
            if i + 1 < len(sql_text) and sql_text[i + 1] == "'":
                current.append("''")
                i += 1
            else:
                in_single_quote = False
                current.append(ch)
        elif ch == ";" and not in_single_quote:
            stmt = "".join(current).strip()
            if stmt:
                statements.append(stmt)
            current = []
        else:
            current.append(ch)
        i += 1

    trailing = "".join(current).strip()
    if trailing:
        statements.append(trailing)
    return statements


def ensure_documents_schema(conn: DBConnection) -> None:
    """Recreate legacy `documents` table if it predates `source_view` or wide `doc_id`."""
    cursor = conn.cursor()
    try:
        cursor.execute("SHOW TABLES LIKE 'documents'")
        if cursor.fetchone() is None:
            return
        cursor.execute("SHOW COLUMNS FROM documents")
        columns = {row[0]: str(row[1]).lower() for row in cursor.fetchall()}
        needs_recreate = (
            "source_view" not in columns
            or "varchar(128)" not in columns.get("doc_id", "")
        )
        if needs_recreate:
            print("Upgrading legacy 'documents' table to include source_view and wide doc_id...")
            cursor.execute("DROP TABLE documents")
            conn.commit()
    finally:
        cursor.close()


def apply_schema(conn: DBConnection) -> None:
    """Execute all table and view DDL statements from schema.sql."""
    ensure_documents_schema(conn)
    statements = parse_sql_statements(SCHEMA_PATH)
    cursor = conn.cursor()
    try:
        for stmt in statements:
            cursor.execute(stmt)
        conn.commit()
    finally:
        cursor.close()


def reset_ecommerce_tables(conn: DBConnection) -> None:
    """Truncate the 9 relational e-commerce tables safely for deterministic re-seeding."""
    tables_in_order = [
        "product_reviews",
        "shipments",
        "payments",
        "order_items",
        "orders",
        "products",
        "customers",
        "brands",
        "categories",
    ]
    cursor = conn.cursor()
    try:
        cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
        for table in tables_in_order:
            cursor.execute(f"TRUNCATE TABLE {table}")
        cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
        conn.commit()
    finally:
        cursor.close()


def seed_ecommerce() -> None:
    """Apply schema.sql directly to TiDB and seed 200 deterministic e-commerce orders."""
    settings = load_settings()
    rng = random.Random(SEED_VALUE)

    conn = create_db_connection(settings)
    cursor = None
    try:
        print("Applying schema.sql (9 tables, documents table, and 4 RAG SQL views)...")
        apply_schema(conn)

        print("Resetting e-commerce tables for clean deterministic seed...")
        reset_ecommerce_tables(conn)

        cursor = conn.cursor()

        # 1. Categories
        cursor.executemany(
            "INSERT INTO categories (code, name, description) VALUES (%s, %s, %s)",
            CATEGORIES,
        )
        cursor.execute("SELECT code, id FROM categories")
        category_ids = {code: cid for code, cid in cursor.fetchall()}

        # 2. Brands
        cursor.executemany(
            "INSERT INTO brands (name, country, warranty_months) VALUES (%s, %s, %s)",
            BRANDS,
        )
        cursor.execute("SELECT name, id FROM brands")
        brand_ids = {name: bid for name, bid in cursor.fetchall()}

        # 3. Products
        product_rows = [
            (sku, name, category_ids[cat_code], brand_ids[brand_name], price, stock, specs, 1)
            for sku, name, cat_code, brand_name, price, stock, specs in PRODUCTS
        ]
        cursor.executemany(
            """
            INSERT INTO products (sku, name, category_id, brand_id, price, stock, specs, is_active)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            product_rows,
        )
        cursor.execute("SELECT id, sku, price FROM products ORDER BY id")
        product_catalog = list(cursor.fetchall())

        # 4. Customers
        cursor.executemany(
            """
            INSERT INTO customers (customer_code, full_name, email, city, tier, joined_at)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            CUSTOMERS,
        )
        cursor.execute("SELECT id, customer_code FROM customers ORDER BY id")
        customer_list = list(cursor.fetchall())

        # 5. Generate 200 realistic orders, items, payments, shipments, and reviews
        start_dt = datetime(2026, 1, 2, 8, 0, 0)
        span_days = 177  # Jan 2, 2026 through Jun 28, 2026
        statuses = ["completed", "shipped", "processing", "pending_payment", "cancelled"]
        status_weights = [62, 13, 10, 8, 7]

        order_rows = []
        planned_items: list[tuple[int, int, int, int, int]] = []  # (order_idx, product_id, qty, unit_price, subtotal)
        payment_rows = []
        shipment_rows = []
        completed_pairs: list[tuple[int, int, int, datetime]] = []  # (product_id, customer_id, order_idx, delivered_at)

        for idx in range(1, TOTAL_ORDERS + 1):
            order_code = f"ORD-2026-{idx:04d}"
            customer_id, _ = rng.choice(customer_list)
            day_offset = int((idx - 1) * span_days / TOTAL_ORDERS) + rng.randint(0, 2)
            day_offset = min(day_offset, span_days)
            order_date = start_dt + timedelta(
                days=day_offset,
                hours=rng.randint(0, 13),
                minutes=rng.randint(0, 59),
            )
            status = rng.choices(statuses, weights=status_weights, k=1)[0]
            notes = rng.choice(ORDER_NOTES)

            # Pick 1-4 unique products for this order
            num_items = rng.choices([1, 2, 3, 4], weights=[45, 32, 16, 7], k=1)[0]
            chosen_products = rng.sample(product_catalog, k=num_items)

            total_amount = 0
            order_product_ids = []
            for prod_id, _sku, unit_price in chosen_products:
                qty = rng.choices([1, 2, 3], weights=[72, 21, 7], k=1)[0]
                subtotal = unit_price * qty
                total_amount += subtotal
                planned_items.append((idx, prod_id, qty, unit_price, subtotal))
                order_product_ids.append(prod_id)

            order_rows.append((order_code, customer_id, order_date, status, total_amount, notes))

            # Coherent payment
            pay_method = rng.choice(PAYMENT_METHODS)
            if status in {"completed", "shipped", "processing"}:
                pay_status = "paid"
                paid_at = order_date + timedelta(minutes=rng.randint(10, 180))
            elif status == "pending_payment":
                pay_status = "pending"
                paid_at = None
            else:
                pay_status = rng.choice(["failed", "refunded"])
                paid_at = None if pay_status == "failed" else order_date + timedelta(minutes=30)
            payment_rows.append((idx, pay_method, pay_status, paid_at, total_amount))

            # Coherent shipment
            courier_name, courier_prefix = rng.choice(COURIERS)
            if status == "completed":
                ship_status = "delivered"
                tracking = f"{courier_prefix}2026{idx:05d}"
                shipped_at = order_date + timedelta(hours=rng.randint(6, 30))
                delivered_at = shipped_at + timedelta(days=rng.randint(1, 4), hours=rng.randint(1, 10))
                for prod_id in order_product_ids:
                    completed_pairs.append((prod_id, customer_id, idx, delivered_at))
            elif status == "shipped":
                ship_status = "in_transit"
                tracking = f"{courier_prefix}2026{idx:05d}"
                shipped_at = order_date + timedelta(hours=rng.randint(6, 30))
                delivered_at = None
            elif status == "processing":
                ship_status = "packing"
                tracking = None
                shipped_at = None
                delivered_at = None
            elif status == "pending_payment":
                ship_status = "waiting_payment"
                tracking = None
                shipped_at = None
                delivered_at = None
            else:
                ship_status = "cancelled"
                tracking = None
                shipped_at = None
                delivered_at = None
            shipment_rows.append((idx, courier_name, tracking, ship_status, shipped_at, delivered_at))

        cursor.executemany(
            """
            INSERT INTO orders (order_code, customer_id, order_date, status, total_amount, notes)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            order_rows,
        )

        # Map order_code -> inserted DB id
        cursor.execute("SELECT order_code, id FROM orders")
        order_id_by_code = {code: oid for code, oid in cursor.fetchall()}
        order_id_for_idx = {idx: order_id_by_code[f"ORD-2026-{idx:04d}"] for idx in range(1, TOTAL_ORDERS + 1)}

        item_insert_rows = [
            (order_id_for_idx[idx], prod_id, qty, unit_price, subtotal)
            for idx, prod_id, qty, unit_price, subtotal in planned_items
        ]
        cursor.executemany(
            """
            INSERT INTO order_items (order_id, product_id, quantity, unit_price, subtotal)
            VALUES (%s, %s, %s, %s, %s)
            """,
            item_insert_rows,
        )

        payment_insert_rows = [
            (order_id_for_idx[idx], method, pay_status, paid_at, amount)
            for idx, method, pay_status, paid_at, amount in payment_rows
        ]
        cursor.executemany(
            """
            INSERT INTO payments (order_id, payment_method, payment_status, paid_at, amount)
            VALUES (%s, %s, %s, %s, %s)
            """,
            payment_insert_rows,
        )

        shipment_insert_rows = [
            (order_id_for_idx[idx], courier, tracking, ship_status, shipped_at, delivered_at)
            for idx, courier, tracking, ship_status, shipped_at, delivered_at in shipment_rows
        ]
        cursor.executemany(
            """
            INSERT INTO shipments (order_id, courier, tracking_number, shipping_status, shipped_at, delivered_at)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            shipment_insert_rows,
        )

        # 6. Product reviews (~120 reviews from completed order items)
        review_sample_size = min(120, len(completed_pairs))
        sampled_reviews = rng.sample(completed_pairs, k=review_sample_size)
        review_rows = []
        for prod_id, customer_id, order_idx, delivered_at in sampled_reviews:
            rating = rng.choices([5, 4, 3, 2], weights=[55, 30, 11, 4], k=1)[0]
            comment = rng.choice(REVIEW_COMMENTS[rating])
            review_created_at = delivered_at + timedelta(days=rng.randint(1, 5))
            review_rows.append(
                (prod_id, customer_id, order_id_for_idx[order_idx], rating, comment, review_created_at)
            )

        cursor.executemany(
            """
            INSERT INTO product_reviews (product_id, customer_id, order_id, rating, comment, created_at)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            review_rows,
        )

        conn.commit()
        print(
            f"Seeded e-commerce database '{settings.db_name}': "
            f"{len(CATEGORIES)} categories, {len(BRANDS)} brands, {len(PRODUCTS)} products, "
            f"{len(CUSTOMERS)} customers, {len(order_rows)} orders, {len(item_insert_rows)} order_items, "
            f"{len(payment_insert_rows)} payments, {len(shipment_insert_rows)} shipments, "
            f"{len(review_rows)} product_reviews."
        )
    except Exception:
        conn.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        conn.close()


def main() -> int:
    try:
        seed_ecommerce()
        return 0
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1
    except mysql.connector.Error as exc:
        print(f"Database error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
