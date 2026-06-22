-- SQL-native alternative to seed_data.py.
-- Run after schema.sql, e.g.: psql -f db/seed.sql "$ADMIN_DATABASE_URL"

TRUNCATE order_items, orders, products, customers RESTART IDENTITY CASCADE;

-- Customers: 60 random names/emails with created_at in the last year
INSERT INTO customers (name, email, created_at)
SELECT
    fn || ' ' || ln,
    lower(fn) || '.' || lower(ln) || floor(random() * 999)::int || '@example.com',
    CURRENT_DATE - (random() * 365)::int
FROM (
    SELECT
        (ARRAY['Alex','Jordan','Taylor','Morgan','Casey','Riley','Jamie','Avery',
               'Quinn','Reese','Sam','Drew','Cameron','Skyler','Rohan','Priya'])[ceil(random() * 16)] AS fn,
        (ARRAY['Smith','Johnson','Patel','Garcia','Kim','Brown','Davis','Lopez',
               'Nguyen','Clark','Lewis','Walker','Hall','Young','Allen','Sharma'])[ceil(random() * 16)] AS ln
    FROM generate_series(1, 60)
) t;

-- Products: 20 fixed products across a few categories
INSERT INTO products (name, category, price) VALUES
    ('Wireless Mouse', 'Electronics', 24.99),
    ('Mechanical Keyboard', 'Electronics', 89.99),
    ('USB-C Hub', 'Electronics', 34.50),
    ('Desk Lamp', 'Home & Kitchen', 19.99),
    ('Standing Desk', 'Office Supplies', 249.00),
    ('Notebook Set', 'Office Supplies', 9.99),
    ('Ergonomic Chair', 'Office Supplies', 199.99),
    ('Coffee Mug', 'Home & Kitchen', 12.50),
    ('Bluetooth Speaker', 'Electronics', 45.00),
    ('Webcam', 'Electronics', 59.99),
    ('Monitor Stand', 'Office Supplies', 29.99),
    ('Backpack', 'Apparel', 54.99),
    ('Water Bottle', 'Home & Kitchen', 14.99),
    ('Desk Organizer', 'Office Supplies', 17.50),
    ('Headphones', 'Electronics', 79.99),
    ('Phone Stand', 'Electronics', 11.99),
    ('Whiteboard', 'Office Supplies', 39.99),
    ('Sticky Notes', 'Office Supplies', 4.99),
    ('Action Figure', 'Toys', 15.99),
    ('Puzzle Set', 'Toys', 22.99);

-- Orders: 394 orders spread over the last 60 days with weighted random statuses,
-- plus 6 guaranteed orders dated today (so "new orders today" has a real answer).
INSERT INTO orders (customer_id, status, order_date, total_amount)
SELECT
    (SELECT id FROM customers ORDER BY random() LIMIT 1),
    CASE
        WHEN r < 0.15 THEN 'pending'
        WHEN r < 0.35 THEN 'in_progress'
        WHEN r < 0.55 THEN 'shipped'
        WHEN r < 0.90 THEN 'delivered'
        ELSE 'cancelled'
    END,
    CURRENT_DATE - (random() * 60)::int,
    0
FROM (
    SELECT random() AS r FROM generate_series(1, 394)
) t;

INSERT INTO orders (customer_id, status, order_date, total_amount)
SELECT
    (SELECT id FROM customers ORDER BY random() LIMIT 1),
    (ARRAY['pending', 'in_progress'])[ceil(random() * 2)],
    CURRENT_DATE,
    0
FROM generate_series(1, 6);

-- Order items: each order gets 1-4 distinct random products with quantity 1-3
INSERT INTO order_items (order_id, product_id, quantity)
SELECT o.id, p.id, (floor(random() * 3) + 1)::int
FROM orders o
CROSS JOIN LATERAL (
    SELECT id FROM products ORDER BY random() LIMIT (floor(random() * 4) + 1)::int
) p;

-- Backfill order totals from their items
UPDATE orders o
SET total_amount = sub.total
FROM (
    SELECT oi.order_id, SUM(oi.quantity * p.price) AS total
    FROM order_items oi
    JOIN products p ON p.id = oi.product_id
    GROUP BY oi.order_id
) sub
WHERE o.id = sub.order_id;
