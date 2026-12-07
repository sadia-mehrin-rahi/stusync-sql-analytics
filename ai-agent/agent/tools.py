"""Tools the agent can call. Each function's docstring is what Gemini reads."""
import os
import re

import pandas as pd
from sqlalchemy import create_engine, text

engine = create_engine(os.environ["DATABASE_URL"])

MAX_ROWS = 200


def get_schema() -> str:
    """Return every table in the StuSync database with its columns and data types.
    Call this first, before writing any SQL."""
    q = """
        SELECT table_name, column_name, data_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
        ORDER BY table_name, ordinal_position
    """
    with engine.connect() as conn:
        df = pd.read_sql(text(q), conn)
    lines = []
    for table, cols in df.groupby("table_name", sort=False):
        col_list = ", ".join(f"{c} ({t})" for c, t in zip(cols.column_name, cols.data_type))
        lines.append(f"{table}: {col_list}")
    return "\n".join(lines)


def run_sql(query: str) -> str:
    """Run one read-only SQL query (SELECT or WITH) on the PostgreSQL database
    and return the result as CSV text.

    Args:
        query: a single PostgreSQL SELECT statement.
    """
    q = query.strip().rstrip(";")
    if not re.match(r"^(select|with)\b", q, re.IGNORECASE):
        return "ERROR: only SELECT or WITH queries are allowed."
    if ";" in q:
        return "ERROR: send one query at a time."

    try:
        with engine.connect() as conn:
            conn.execute(text("SET TRANSACTION READ ONLY"))
            df = pd.read_sql(text(q), conn)
            conn.rollback()
    except Exception as e:
        # The error goes back to the model so it can fix its own query
        return f"SQL ERROR: {str(e).splitlines()[0]}"

    if df.empty:
        return "Query ran fine but returned 0 rows."
    note = ""
    if len(df) > MAX_ROWS:
        note = f"\n(showing first {MAX_ROWS} of {len(df)} rows)"
        df = df.head(MAX_ROWS)
    return df.to_csv(index=False) + note


TOOLS = [get_schema, run_sql]
TOOL_MAP = {f.__name__: f for f in TOOLS}
