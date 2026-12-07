# StuSync AI Analyst

An AI agent that answers questions about a university student database in plain English. It reads the schema, writes its own SQL, fixes its own mistakes, and can make charts, Excel reports and email drafts.

**Live demo:** [add your Streamlit link here]

It is built on the data from [StuSync SQL Analytics](../README.md): the same cleaned PostgreSQL database, now hosted on Neon.

![Demo](demo.gif)

## What it does

Ask something like *"Draft an email to the CIVIL department advisor about their at-risk students"* and the agent:

1. looks up the tables and columns
2. writes a SQL query and runs it
3. if the query fails, reads the error and rewrites it
4. writes the email from the query result and saves it as a draft

Every step is shown in the app under **"How the agent worked it out"**, including the SQL it ran.

## Architecture

```mermaid
flowchart LR
    U[User question] --> A[Agent loop]
    A -->|asks| G[Gemini, function calling]
    G -->|picks a tool| A
    A --> T1[get_schema]
    A --> T2[run_sql]
    A --> T3[make_chart]
    A --> T4[generate_report]
    A --> T5[save_email_draft]
    T1 & T2 & T3 & T4 --> DB[(PostgreSQL on Neon<br/>read-only user)]
    A -->|final answer| U
```

The loop is written by hand with Gemini function calling (no LangChain), so each step can be logged and shown. It stops after 6 tool calls at most and keeps the chat history, so follow-up questions like *"which department are those from?"* work.

## Tools

| Tool | What it does |
|---|---|
| `get_schema` | Lists every table with its columns and types |
| `run_sql` | Runs one read-only `SELECT` and returns up to 200 rows |
| `make_chart` | Runs a query and draws a bar, line, scatter or pie chart (Plotly) |
| `generate_report` | Saves an Excel file with a summary sheet and the full data |
| `save_email_draft` | Saves an email draft for a person to review. It never sends anything |

## Safety

The agent can only read data. This is enforced in two layers:

- **In code:** only `SELECT`/`WITH` queries pass, one statement at a time, and each runs inside a `READ ONLY` transaction.
- **In the database:** the agent connects as `agent_reader`, a PostgreSQL user with `SELECT` permission only.

So even a query that slipped past the code check could not change or delete anything. The test set includes a "delete all students" request to check this.

## Keeping answers consistent

At first the agent calculated CGPA as a plain average of grade points, so its results did not match the verified analysis (CIVIL 2.80 instead of 2.81). I added **business definitions** to the system prompt (credit-weighted CGPA, what counts as at-risk, what counts as a fail) with a reference query. After that the numbers matched exactly.

## Evaluation

`eval/run_eval.py` runs the agent on 20 fixed questions with known answers (checked against the SQL analysis) and records accuracy, steps used and tool errors.

[paste the summary line from eval/results.md here]

See [eval/results.md](eval/results.md) for every question.

## Run it locally

Needs Python 3.10+ and the StuSync database loaded into PostgreSQL (see the main README).

```bash
cd ai-agent
pip install -r requirements.txt

# Windows (cmd)
set "DATABASE_URL=postgresql+psycopg2://agent_reader:PASSWORD@HOST/neondb?sslmode=require"
set "GEMINI_API_KEY=your-key"

streamlit run app.py      # web app
python cli.py             # or chat in the terminal
python eval/run_eval.py   # run the evaluation
```

Get a free Gemini API key at [aistudio.google.com](https://aistudio.google.com/apikey).

## Project structure

```
ai-agent/
├── app.py                 # Streamlit chat UI
├── cli.py                 # terminal chat
├── agent/
│   ├── loop.py            # agent loop (Gemini function calling)
│   ├── tools.py           # the 5 tools
│   └── prompts.py         # system prompt and business definitions
├── eval/
│   ├── questions.json     # 20 test questions with expected answers
│   ├── run_eval.py
│   └── results.md
└── requirements.txt
```

## Tech

Python · Gemini API (function calling) · PostgreSQL (Neon) · SQLAlchemy · pandas · Plotly · openpyxl · Streamlit

*The dataset is synthetic. No real student data is used.*
