-- Normalized e-commerce relational schema, RAG SQL views, and vector store
-- table for TiDB Cloud (embedding dimension 1024 matches BAAI/bge-m3).

CREATE TABLE IF NOT EXISTS categories (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(16) NOT NULL,
    name VARCHAR(100) NOT NULL,
    description TEXT NOT NULL,
    UNIQUE KEY uq_categories_code (code)
);

CREATE TABLE IF NOT EXISTS brands (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    country VARCHAR(64) NOT NULL,
    warranty_months INT NOT NULL,
    UNIQUE KEY uq_brands_name (name)
);

CREATE TABLE IF NOT EXISTS products (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    sku VARCHAR(32) NOT NULL,
    name VARCHAR(150) NOT NULL,
    category_id BIGINT NOT NULL,
    brand_id BIGINT NOT NULL,
    price BIGINT NOT NULL,
    stock INT NOT NULL,
    specs TEXT NOT NULL,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    UNIQUE KEY uq_products_sku (sku),
    KEY idx_products_category (category_id),
    KEY idx_products_brand (brand_id),
    CONSTRAINT fk_products_category FOREIGN KEY (category_id) REFERENCES categories(id),
    CONSTRAINT fk_products_brand FOREIGN KEY (brand_id) REFERENCES brands(id)
);

CREATE TABLE IF NOT EXISTS customers (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    customer_code VARCHAR(32) NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(150) NOT NULL,
    city VARCHAR(80) NOT NULL,
    tier VARCHAR(32) NOT NULL,
    joined_at DATE NOT NULL,
    UNIQUE KEY uq_customers_code (customer_code),
    UNIQUE KEY uq_customers_email (email)
);

CREATE TABLE IF NOT EXISTS orders (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    order_code VARCHAR(32) NOT NULL,
    customer_id BIGINT NOT NULL,
    order_date DATETIME NOT NULL,
    status VARCHAR(32) NOT NULL,
    total_amount BIGINT NOT NULL,
    notes TEXT,
    UNIQUE KEY uq_orders_code (order_code),
    KEY idx_orders_customer (customer_id),
    KEY idx_orders_date (order_date),
    CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE IF NOT EXISTS order_items (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INT NOT NULL,
    unit_price BIGINT NOT NULL,
    subtotal BIGINT NOT NULL,
    KEY idx_order_items_order (order_id),
    KEY idx_order_items_product (product_id),
    CONSTRAINT fk_order_items_order FOREIGN KEY (order_id) REFERENCES orders(id),
    CONSTRAINT fk_order_items_product FOREIGN KEY (product_id) REFERENCES products(id)
);

CREATE TABLE IF NOT EXISTS payments (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    payment_method VARCHAR(32) NOT NULL,
    payment_status VARCHAR(32) NOT NULL,
    paid_at DATETIME NULL,
    amount BIGINT NOT NULL,
    UNIQUE KEY uq_payments_order (order_id),
    CONSTRAINT fk_payments_order FOREIGN KEY (order_id) REFERENCES orders(id)
);

CREATE TABLE IF NOT EXISTS shipments (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    courier VARCHAR(32) NOT NULL,
    tracking_number VARCHAR(64) NULL,
    shipping_status VARCHAR(32) NOT NULL,
    shipped_at DATETIME NULL,
    delivered_at DATETIME NULL,
    UNIQUE KEY uq_shipments_order (order_id),
    CONSTRAINT fk_shipments_order FOREIGN KEY (order_id) REFERENCES orders(id)
);

CREATE TABLE IF NOT EXISTS product_reviews (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    product_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    rating TINYINT NOT NULL,
    comment TEXT NOT NULL,
    created_at DATETIME NOT NULL,
    KEY idx_reviews_product (product_id),
    KEY idx_reviews_customer (customer_id),
    KEY idx_reviews_order (order_id),
    CONSTRAINT fk_reviews_product FOREIGN KEY (product_id) REFERENCES products(id),
    CONSTRAINT fk_reviews_customer FOREIGN KEY (customer_id) REFERENCES customers(id),
    CONSTRAINT fk_reviews_order FOREIGN KEY (order_id) REFERENCES orders(id)
);

CREATE TABLE IF NOT EXISTS documents (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    doc_id VARCHAR(128) NOT NULL,
    source_view VARCHAR(64) NOT NULL,
    text TEXT NOT NULL,
    embedding VECTOR(1024) NOT NULL,
    UNIQUE KEY uq_documents_doc_id (doc_id),
    KEY idx_documents_source_view (source_view)
);

CREATE OR REPLACE VIEW v_rag_product_catalog AS
SELECT
    p.sku,
    p.name AS product_name,
    c.code AS category_code,
    c.name AS category_name,
    b.name AS brand_name,
    b.country AS brand_country,
    b.warranty_months,
    p.price,
    p.stock,
    p.specs,
    p.is_active,
    COALESCE(rev.review_count, 0) AS review_count,
    COALESCE(rev.avg_rating, 0.0) AS avg_rating,
    COALESCE(sales.total_units_sold, 0) AS total_units_sold,
    COALESCE(sales.total_revenue, 0) AS total_revenue
FROM products p
JOIN categories c ON c.id = p.category_id
JOIN brands b ON b.id = p.brand_id
LEFT JOIN (
    SELECT
        product_id,
        COUNT(*) AS review_count,
        ROUND(AVG(rating), 2) AS avg_rating
    FROM product_reviews
    GROUP BY product_id
) rev ON rev.product_id = p.id
LEFT JOIN (
    SELECT
        oi.product_id,
        SUM(oi.quantity) AS total_units_sold,
        SUM(oi.subtotal) AS total_revenue
    FROM order_items oi
    JOIN orders o ON o.id = oi.order_id
    WHERE o.status <> 'cancelled'
    GROUP BY oi.product_id
) sales ON sales.product_id = p.id;

CREATE OR REPLACE VIEW v_rag_order_details AS
SELECT
    o.order_code,
    o.order_date,
    o.status AS order_status,
    o.total_amount,
    o.notes,
    cu.customer_code,
    cu.full_name AS customer_name,
    cu.city AS customer_city,
    cu.tier AS customer_tier,
    pay.payment_method,
    pay.payment_status,
    pay.paid_at,
    sh.courier,
    sh.tracking_number,
    sh.shipping_status,
    sh.shipped_at,
    sh.delivered_at,
    items.line_item_count,
    items.total_quantity,
    items.items_summary
FROM orders o
JOIN customers cu ON cu.id = o.customer_id
LEFT JOIN payments pay ON pay.order_id = o.id
LEFT JOIN shipments sh ON sh.order_id = o.id
LEFT JOIN (
    SELECT
        oi.order_id,
        COUNT(*) AS line_item_count,
        SUM(oi.quantity) AS total_quantity,
        GROUP_CONCAT(
            CONCAT(p.name, ' [', p.sku, '] x', oi.quantity, ' (Rp', oi.subtotal, ')')
            ORDER BY oi.id
            SEPARATOR '; '
        ) AS items_summary
    FROM order_items oi
    JOIN products p ON p.id = oi.product_id
    GROUP BY oi.order_id
) items ON items.order_id = o.id;

CREATE OR REPLACE VIEW v_rag_sales_summary AS
SELECT
    DATE_FORMAT(o.order_date, '%Y-%m') AS sales_month,
    c.code AS category_code,
    c.name AS category_name,
    COUNT(DISTINCT o.id) AS total_orders,
    COUNT(DISTINCT CASE WHEN o.status = 'completed' THEN o.id END) AS completed_orders,
    COUNT(DISTINCT CASE WHEN o.status = 'cancelled' THEN o.id END) AS cancelled_orders,
    COALESCE(SUM(CASE WHEN o.status <> 'cancelled' THEN oi.quantity ELSE 0 END), 0) AS total_units_sold,
    COALESCE(SUM(CASE WHEN o.status <> 'cancelled' THEN oi.subtotal ELSE 0 END), 0) AS gross_revenue,
    COALESCE(SUM(CASE WHEN o.status = 'completed' THEN oi.subtotal ELSE 0 END), 0) AS completed_revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.id
JOIN products p ON p.id = oi.product_id
JOIN categories c ON c.id = p.category_id
GROUP BY DATE_FORMAT(o.order_date, '%Y-%m'), c.code, c.name;

CREATE OR REPLACE VIEW v_rag_customer_summary AS
SELECT
    cu.customer_code,
    cu.full_name,
    cu.city,
    cu.tier,
    cu.joined_at,
    COALESCE(ord.total_orders, 0) AS total_orders,
    COALESCE(ord.completed_orders, 0) AS completed_orders,
    COALESCE(ord.cancelled_orders, 0) AS cancelled_orders,
    COALESCE(ord.total_spent, 0) AS total_spent,
    ord.last_order_date,
    COALESCE(cats.purchased_categories, 'Belum ada transaksi') AS purchased_categories
FROM customers cu
LEFT JOIN (
    SELECT
        customer_id,
        COUNT(*) AS total_orders,
        SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS completed_orders,
        SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END) AS cancelled_orders,
        COALESCE(SUM(CASE WHEN status <> 'cancelled' THEN total_amount ELSE 0 END), 0) AS total_spent,
        MAX(order_date) AS last_order_date
    FROM orders
    GROUP BY customer_id
) ord ON ord.customer_id = cu.id
LEFT JOIN (
    SELECT
        o.customer_id,
        GROUP_CONCAT(DISTINCT c.name ORDER BY c.name SEPARATOR ', ') AS purchased_categories
    FROM orders o
    JOIN order_items oi ON oi.order_id = o.id
    JOIN products p ON p.id = oi.product_id
    JOIN categories c ON c.id = p.category_id
    WHERE o.status <> 'cancelled'
    GROUP BY o.customer_id
) cats ON cats.customer_id = cu.id;
