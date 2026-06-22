"""Database access helpers: connection, schema introspection, and safe query execution."""
import os

import psycopg2
import psycopg2.extras
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://app_readonly:readonly_pw@localhost:5432/orders_db"
)

QUERY_TIMEOUT_MS = 5000

# Tables the assistant is allowed to know about / query.
KNOWN_TABLES = ["customers", "products", "orders", "order_items"]


def get_connection():
    return psycopg2.connect(DATABASE_URL)


def get_schema_description() -> str:
    """Return a human-readable description of the known tables and their columns."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        lines = []
        for table in KNOWN_TABLES:
            cur.execute(
                "SELECT column_name, data_type FROM information_schema.columns "
                "WHERE table_name = %s ORDER BY ordinal_position",
                (table,),
            )
            columns = cur.fetchall()
            col_desc = ", ".join(f"{name} {dtype}" for name, dtype in columns)
            lines.append(f"{table}({col_desc})")
        cur.close()
    finally:
        conn.close()

    lines.append(
        "Notes: orders.status is one of 'pending', 'in_progress', 'shipped', "
        "'delivered', 'cancelled'. order_date is a DATE. Use CURRENT_DATE for 'today'."
    )
    return "\n".join(lines)


def run_query(sql: str, limit: int = 200):
    """Execute a validated read-only SQL query and return (columns, rows)."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(f"SET statement_timeout = {QUERY_TIMEOUT_MS}")
        cur.execute(sql)
        columns = [desc[0] for desc in cur.description] if cur.description else []
        rows = cur.fetchmany(limit)
        cur.close()
        return columns, rows
    finally:
        conn.close()
