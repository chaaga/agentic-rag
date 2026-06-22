# Order Query Assistant

A small NL-to-SQL learning project: ask plain-English questions about orders
("How many orders are in progress?", "How many new orders came in today?") and get
an answer backed by a real Postgres query.

## Setup

1. Copy `.env.example` to `.env` and fill in `OPENAI_API_KEY`.

2. Start Postgres (creates the schema, read-only role, and sample data automatically
   on first run):

   ```
   docker compose up -d
   ```

3. Install Python dependencies:

   ```
   pip install -r requirements.txt
   ```

4. Run the app:

   ```
   streamlit run app/streamlit_app.py
   ```

## How it works

1. The app introspects the database schema (`app/db.py`).
2. Your question + schema are sent to an LLM to generate a SQL `SELECT` statement
   (`app/sql_agent.py`).
3. The generated SQL is validated (must be a single read-only `SELECT`, no
   forbidden keywords) before it's run against the database via a read-only role.
4. The query results are sent back to the LLM to produce a short natural-language
   answer, shown in the Streamlit chat UI alongside the SQL and raw results.

## Safety guardrails

- The app connects with a dedicated `app_readonly` Postgres role that only has
  `SELECT` privileges — even a buggy generated query can't modify data.
- Generated SQL is checked: must start with `SELECT`, no multiple statements, no
  DDL/DML keywords (`INSERT`, `UPDATE`, `DELETE`, `DROP`, etc.), and a `LIMIT` is
  added automatically if missing.

## Planned next steps

- Replace the Streamlit UI with a FastAPI backend + simple HTML/JS frontend.
