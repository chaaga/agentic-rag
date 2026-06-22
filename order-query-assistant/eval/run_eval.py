"""Execution-accuracy eval: compare LLM-generated SQL results against golden SQL results.

Run from the project root:
    python eval/run_eval.py
"""
import os
import sys
from decimal import Decimal

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

from db import run_query  # noqa: E402
from sql_agent import answer_question  # noqa: E402
from golden_set import GOLDEN_SET  # noqa: E402


def normalize_rows(rows):
    def normalize_value(v):
        if isinstance(v, Decimal):
            return round(float(v), 2)
        if isinstance(v, float):
            return round(v, 2)
        return v

    return sorted(tuple(normalize_value(v) for v in row) for row in rows)


def run_eval():
    passed = 0
    failures = []

    for item in GOLDEN_SET:
        question = item["question"]
        _, golden_rows = run_query(item["sql"])
        expected = normalize_rows(golden_rows)

        result = answer_question(question)
        actual = normalize_rows(result["rows"])

        ok = expected == actual
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {question}")
        if ok:
            passed += 1
        else:
            print(f"  expected SQL: {item['sql']}")
            print(f"  expected result: {expected}")
            print(f"  generated SQL:   {result['sql']}")
            print(f"  generated result: {actual}")
            failures.append(item)

    total = len(GOLDEN_SET)
    print(f"\n{passed}/{total} passed ({passed / total:.0%})")


if __name__ == "__main__":
    run_eval()
