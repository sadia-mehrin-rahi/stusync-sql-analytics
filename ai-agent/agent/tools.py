"""Tools the agent can call. Each function's docstring is what Gemini reads."""
import os
import re
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.express as px
from sqlalchemy import create_engine, text

engine = create_engine(os.environ["DATABASE_URL"])

MAX_ROWS = 200
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "outputs"

# Charts and files made in the current turn; the Streamlit UI shows these
LAST_CHARTS = []
LAST_FILES = []


# ---------- helpers (not tools) ----------

def _safe_name(title: str) -> str:
    name = re.sub(r"[^A-Za-z0-9]+", "_", title).strip("_").lower()
    return f"{name[:40] or 'output'}_{datetime.now():%H%M%S}"


def _read_query(query: str):
    """Run a read-only query. Returns (DataFrame, None) or (None, error_text)."""
    q = query.strip().rstrip(";")
    if not re.match(r"^(select|with)\b", q, re.IGNORECASE):
        return None, "ERROR: only SELECT or WITH queries are allowed."
    if ";" in q:
        return None, "ERROR: send one query at a time."
    try:
        with engine.connect() as conn:
            if engine.dialect.name == "postgresql":
                conn.execute(text("SET TRANSACTION READ ONLY"))
            df = pd.read_sql(text(q), conn)
            conn.rollback()
        return df, None
    except Exception as e:
        # The error goes back to the model so it can fix its own query
        return None, f"SQL ERROR: {str(e).splitlines()[0]}"


# ---------- tools ----------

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
    if df.empty:
        return ("NO TABLES FOUND. The database is empty or this user has no access. "
                "Stop and tell the user to load the data first.")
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
    df, err = _read_query(query)
    if err:
        return err
    if df.empty:
        return "Query ran fine but returned 0 rows."
    note = ""
    if len(df) > MAX_ROWS:
        note = f"\n(showing first {MAX_ROWS} of {len(df)} rows)"
        df = df.head(MAX_ROWS)
    return df.to_csv(index=False) + note


def make_chart(query: str, chart_type: str, x: str, y: str, title: str) -> str:
    """Run a SELECT query and draw its result as a chart, saved as an HTML file.
    Test the query with run_sql first so you know the column names.

    Args:
        query: SELECT query whose result holds the x and y columns.
        chart_type: one of "bar", "line", "scatter", "pie".
        x: column for the x-axis (for pie: the category labels).
        y: column for the y-axis (for pie: the values).
        title: chart title.
    """
    df, err = _read_query(query)
    if err:
        return err
    if df.empty:
        return "Query returned 0 rows, nothing to chart."
    missing = [c for c in (x, y) if c not in df.columns]
    if missing:
        return f"ERROR: column(s) {missing} not in result. Available: {list(df.columns)}"

    makers = {
        "bar": lambda: px.bar(df, x=x, y=y, title=title, text_auto=True),
        "line": lambda: px.line(df, x=x, y=y, title=title, markers=True),
        "scatter": lambda: px.scatter(df, x=x, y=y, title=title),
        "pie": lambda: px.pie(df, names=x, values=y, title=title),
    }
    if chart_type not in makers:
        return f"ERROR: chart_type must be one of {list(makers)}."
    fig = makers[chart_type]()

    OUTPUT_DIR.mkdir(exist_ok=True)
    path = OUTPUT_DIR / f"chart_{_safe_name(title)}.html"
    fig.write_html(path)
    LAST_CHARTS.append(fig)
    return f"Chart saved: {path}"


def generate_report(title: str, summary: str, query: str) -> str:
    """Create an Excel report: a Summary sheet with your findings and a Data sheet
    with the full result of the query. Use it when the user asks for a report,
    file or export.

    Args:
        title: report title.
        summary: your findings in 2-5 short sentences, based only on query results.
        query: SELECT query whose full result goes in the Data sheet.
    """
    df, err = _read_query(query)
    if err:
        return err

    OUTPUT_DIR.mkdir(exist_ok=True)
    path = OUTPUT_DIR / f"report_{_safe_name(title)}.xlsx"
    info = pd.DataFrame({
        "Field": ["Report", "Generated", "Rows of data", "Summary"],
        "Value": [title, f"{datetime.now():%Y-%m-%d %H:%M}", len(df), summary],
    })
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        info.to_excel(writer, sheet_name="Summary", index=False)
        df.to_excel(writer, sheet_name="Data", index=False)
        writer.sheets["Summary"].column_dimensions["A"].width = 15
        writer.sheets["Summary"].column_dimensions["B"].width = 90
        for i, col in enumerate(df.columns):
            letter = writer.sheets["Data"].cell(row=1, column=i + 1).column_letter
            width = max(len(str(col)), df[col].astype(str).str.len().max()) + 2
            writer.sheets["Data"].column_dimensions[letter].width = min(width, 40)
    LAST_FILES.append(path)
    return f"Report saved: {path} ({len(df)} rows)"


def save_email_draft(to: str, subject: str, body: str) -> str:
    """Save an email draft as a text file for a person to review and send.
    It does NOT send anything. Use it when the user asks to write, draft or prepare
    an email, e.g. to advisors about at-risk students.

    Args:
        to: who the email is for, e.g. "CSE Department Advisor".
        subject: email subject line.
        body: full email text, using only facts from query results.
    """
    OUTPUT_DIR.mkdir(exist_ok=True)
    path = OUTPUT_DIR / f"email_{_safe_name(subject)}.txt"
    path.write_text(f"To: {to}\nSubject: {subject}\n\n{body}\n", encoding="utf-8")
    LAST_FILES.append(path)
    return f"Email draft saved: {path}"


TOOLS = [get_schema, run_sql, make_chart, generate_report, save_email_draft]
TOOL_MAP = {f.__name__: f for f in TOOLS}
