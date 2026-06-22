"""NL -> SQL generation, validation, execution, and natural-language answer formatting."""
import os
import re

from openai import OpenAI
from dotenv import load_dotenv

from db import get_schema_description, run_query

load_dotenv()

client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

FORBIDDEN_KEYWORDS = [
    "insert", "update", "delete", "drop", "alter", "truncate", "grant",
    "revoke", "create", "execute", "call", "merge",
]

DEFAULT_LIMIT = 200


def generate_sql(question: str, schema_description: str) -> str:
    """Ask the LLM to translate a natural-language question into a single SELECT statement."""
    system_prompt = (
        "You are a SQL expert for a Postgres database. Given the schema below and a "
        "business user's question, write a single SELECT statement that answers it.\n\n"
        f"Schema:\n{schema_description}\n\n"
        "Rules:\n"
        "- Output ONLY the SQL query, no explanation, no markdown formatting.\n"
        "- Only generate SELECT statements. Never modify data.\n"
        "- Use CURRENT_DATE for questions about 'today'.\n"
    )

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": question},
        ],
        temperature=0,
    )
    sql = response.choices[0].message.content.strip()
    # Strip markdown code fences if the model added them anyway
    sql = re.sub(r"^```(?:sql)?\s*|\s*```$", "", sql, flags=re.IGNORECASE).strip()
    return sql


def validate_sql(sql: str) -> str:
    """Raise ValueError if the SQL is not a safe single SELECT statement.

    Returns the (possibly limit-augmented) SQL on success.
    """
    stripped = sql.strip().rstrip(";").strip()

    if not re.match(r"(?is)^\s*select\b", stripped):
        raise ValueError("Only SELECT statements are allowed.")

    if ";" in stripped:
        raise ValueError("Multiple statements are not allowed.")

    lowered = stripped.lower()
    for keyword in FORBIDDEN_KEYWORDS:
        if re.search(rf"\b{keyword}\b", lowered):
            raise ValueError(f"Query contains forbidden keyword: {keyword}")

    if not re.search(r"(?is)\blimit\s+\d+", stripped):
        stripped = f"{stripped} LIMIT {DEFAULT_LIMIT}"

    return stripped


def format_answer(question: str, sql: str, columns: list, rows: list) -> str:
    """Ask the LLM to turn query results into a short natural-language answer."""
    preview_rows = rows[:20]
    result_text = f"Columns: {columns}\nRows: {preview_rows}"
    if len(rows) > len(preview_rows):
        result_text += f"\n... ({len(rows)} rows total, truncated for display)"

    system_prompt = (
        "You answer business users' questions about their order data based on SQL "
        "query results. Be concise and direct, using plain language. If the result "
        "is empty, say so clearly."
    )
    user_prompt = (
        f"Question: {question}\nSQL used: {sql}\nQuery result:\n{result_text}\n\n"
        "Answer the question in 1-3 sentences."
    )

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0,
    )
    return response.choices[0].message.content.strip()


def answer_question(question: str) -> dict:
    """Full pipeline: schema -> SQL -> validate -> execute -> natural-language answer.

    Returns a dict with question, sql, columns, rows, and answer (or error).
    """
    schema_description = get_schema_description()
    sql = generate_sql(question, schema_description)

    try:
        validated_sql = validate_sql(sql)
    except ValueError as exc:
        return {
            "question": question,
            "sql": sql,
            "columns": [],
            "rows": [],
            "answer": f"I can't run that query: {exc}",
            "error": str(exc),
        }

    columns, rows = run_query(validated_sql)
    answer = format_answer(question, validated_sql, columns, rows)

    return {
        "question": question,
        "sql": validated_sql,
        "columns": columns,
        "rows": rows,
        "answer": answer,
    }
