"""Golden questions with hand-written SQL for execution-accuracy evaluation.

Each entry's `sql` is a reference query whose *result* (not exact text) the
LLM-generated SQL's result is compared against.
"""

GOLDEN_SET = [
    {
        "question": "How many orders are currently in progress?",
        "sql": "SELECT COUNT(*) FROM orders WHERE status = 'in_progress'",
    },
    {
        "question": "How many orders are pending?",
        "sql": "SELECT COUNT(*) FROM orders WHERE status = 'pending'",
    },
    {
        "question": "How many new orders came in today?",
        "sql": "SELECT COUNT(*) FROM orders WHERE order_date = CURRENT_DATE",
    },
    {
        "question": "How many orders were placed in the last 7 days?",
        "sql": "SELECT COUNT(*) FROM orders WHERE order_date >= CURRENT_DATE - INTERVAL '7 days'",
    },
    {
        "question": "What is the total revenue from delivered orders?",
        "sql": "SELECT SUM(total_amount) FROM orders WHERE status = 'delivered'",
    },
    {
        "question": "How many distinct customers have placed at least one order?",
        "sql": "SELECT COUNT(DISTINCT customer_id) FROM orders",
    },
    {
        "question": "What is the average order value?",
        "sql": "SELECT AVG(total_amount) FROM orders",
    },
    {
        "question": "How many products are in the Electronics category?",
        "sql": "SELECT COUNT(*) FROM products WHERE category = 'Electronics'",
    },
    {
        "question": "What is the price of the most expensive product?",
        "sql": "SELECT MAX(price) FROM products",
    },
    {
        "question": "How many orders have been cancelled?",
        "sql": "SELECT COUNT(*) FROM orders WHERE status = 'cancelled'",
    },
    {
        "question": "What is the total number of orders in the system?",
        "sql": "SELECT COUNT(*) FROM orders",
    },
    {
        "question": "What is the total quantity of items sold across all orders?",
        "sql": "SELECT SUM(quantity) FROM order_items",
    },
    {
        "question": "How many customers signed up in the last 30 days?",
        "sql": "SELECT COUNT(*) FROM customers WHERE created_at >= CURRENT_DATE - INTERVAL '30 days'",
    },
    {
        "question": "What is the average price of products in the Office Supplies category?",
        "sql": "SELECT AVG(price) FROM products WHERE category = 'Office Supplies'",
    },
    {
        "question": "How many shipped orders have a total amount greater than 100?",
        "sql": "SELECT COUNT(*) FROM orders WHERE status = 'shipped' AND total_amount > 100",
    },
    {
        "question": "What is the highest total amount among all orders?",
        "sql": "SELECT MAX(total_amount) FROM orders",
    },
]
