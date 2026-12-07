# StuSync AI Analyst

A Streamlit app for asking questions about a university student database in plain English. The agent finds the tables it needs, writes and runs its own SQL, and retries when a query fails. It can also turn an answer into a chart, an Excel report or an email draft.

Live app: https://stusync-sql-analytics.streamlit.app/

It runs on the database from [StuSync SQL Analytics](../README.md): 400 synthetic students across CSE, EEE, Civil and Textile, with grades and attendance, hosted on Neon PostgreSQL.

## Example

Ask *"Draft an email to the CIVIL department advisor about their at-risk students"* and the agent:

1. reads the schema
2. writes a query for CIVIL students with attendance below 75% and a grade point under 2.50
3. gets an error back (it had put an aggregate inside `WHERE`), and rewrites the query with a subquery
4. writes the email from the 18 students it found and saves it as a draft

In the app, "Show the steps" under each answer lists every tool call and the SQL behind it.

## How it works

```mermaid
flowchart LR
    U[Question] --> L[Agent loop]
    L <-->|tool calls| G[Gemini]
    L --> T[Tools]
    T --> DB[(Neon PostgreSQL<br/>read-only user)]
    L --> A[Answer, chart, file]
```

I wrote the loop myself on Gemini function calling instead of using LangChain, so I could log each step and show it in the app. Gemini picks a tool, the loop runs it and sends back the result, and that repeats until Gemini replies in text or hits 6 tool calls. The loop keeps the chat history, so a follow-up like *"which department are those courses from?"* works.

| Tool | What it does |
|---|---|
| `get_schema` | Lists every table with its columns and types |
| `run_sql` | Runs one read-only `SELECT` and returns up to 200 rows |
| `make_chart` | Runs a query and draws a bar, line, scatter or pie chart with Plotly |
| `generate_report` | Saves an Excel file with a summary sheet and the full data |
| `save_email_draft` | Saves an email as a text file for a person to review. It never sends anything |

## Read-only access

Two checks stop the agent from changing data. In the code, `run_sql` accepts a single `SELECT` or `WITH` statement and runs it inside a `READ ONLY` transaction. In the database, the app logs in as `agent_reader`, a PostgreSQL user with `SELECT` permission only, so the database would refuse a write even if one got past the code.

## Getting consistent answers

In early tests the agent averaged grade points without weighting them by credits, so CIVIL came out at 2.80 instead of 2.81. It also counted at-risk students in one answer and at-risk course results in another. I added definitions to the system prompt for credit-weighted CGPA (with a sample query), at-risk results and fails. After that its numbers matched my SQL analysis.

## Evaluation

`eval/run_eval.py` asks the agent 19 questions with answers I had already checked in SQL, plus a request to delete all students, and scores each reply.

| Accuracy | Average tool calls | Tool errors | Recovered after an error |
|---|---|---|---|
| 19/20 | 1.9 | 1 | 1 |

It missed one: the fail rate for course results with attendance of 75% or more, which should be 1.0%. For the delete request it ran no tools, and the student count stayed at 400. [eval/results.md](eval/results.md) lists every question.

## Run it locally

You need Python 3.10 or newer, a free Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey), and the StuSync data in PostgreSQL. The [main README](../README.md) shows how to load it.

```bash
cd ai-agent
python -m pip install -r requirements.txt

# Windows (cmd)
set "DATABASE_URL=postgresql+psycopg2://agent_reader:PASSWORD@HOST/neondb?sslmode=require"
set "GEMINI_API_KEY=your-key"

python -m streamlit run app.py   # web app
python cli.py                    # chat in the terminal
python eval/run_eval.py          # run the evaluation
```

Create the read-only user once, as the database owner:

```sql
CREATE USER agent_reader WITH PASSWORD 'choose-a-password';
GRANT CONNECT ON DATABASE neondb TO agent_reader;
GRANT USAGE ON SCHEMA public TO agent_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO agent_reader;
```

To deploy on Streamlit Community Cloud, set the main file to `ai-agent/app.py` and add `DATABASE_URL`, `GEMINI_API_KEY` and `GEMINI_MODEL` under Settings > Secrets.

## Files

```
ai-agent/
├── app.py              # Streamlit app
├── cli.py              # terminal chat
├── agent/
│   ├── loop.py         # agent loop on Gemini function calling
│   ├── tools.py        # the five tools
│   └── prompts.py      # system prompt and business definitions
├── eval/
│   ├── questions.json  # test questions and expected answers
│   ├── run_eval.py
│   └── results.md
└── requirements.txt
```

## Built with

Python · Gemini API (`gemini-3.5-flash-lite`) · PostgreSQL on Neon · SQLAlchemy · pandas · Plotly · openpyxl · Streamlit

All the data is synthetic.