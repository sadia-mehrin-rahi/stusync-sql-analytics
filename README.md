# StuSync SQL Analytics

A data project on a student database. I clean a messy export with Python and pandas, load it into PostgreSQL with the students table split by department, analyse it with SQL, and report the results in Excel and Power BI. An AI agent built on the same database answers questions about it in plain English: [try it here](https://stusync-sql-analytics.streamlit.app/).

It is a rebuild of *StuSync: A Smart Student Management System*, my Distributed Database course project at BUBT. I kept the original 6-table design and fragmentation idea and moved it from MongoDB to PostgreSQL so I could analyse the data with SQL.

> The data is synthetic. `scripts/generate_data.py` creates it with a fixed random seed so it looks like a real student-records export, mistakes included. No real student data is used.

## Pipeline

```
data/raw/*.csv  ──►  clean_and_load.py (pandas)  ──►  PostgreSQL (stusync)  ──►  export_report.py  ──►  reports/StuSync_Report.xlsx
   messy export        clean + validate + log           students partitioned       SQL queries             Excel report + charts
                                                           into 4 fragments
                                                                 │
                                                                 ▼
                                               ai-agent/ (Gemini + Streamlit): questions in plain English
```

## AI agent (`ai-agent/`)

[StuSync AI Analyst](https://stusync-sql-analytics.streamlit.app/) is a Streamlit app. You ask something like *"Which courses have a fail rate above 10%?"*, and the agent checks the schema, writes the SQL, runs it and answers from the result. When a query fails it reads the error and tries again. It can also draw charts, build Excel reports and save email drafts.

It runs on Gemini function calling with an agent loop I wrote myself, and reads a copy of this database on Neon through a read-only user. I tested it on 20 questions whose answers I had already worked out with SQL, and it got 19 right. Details are in [ai-agent/README.md](ai-agent/README.md).

## Dataset

| Table | Rows | Notes |
|---|---|---|
| departments | 4 | CSE, EEE, CIVIL, TEXTILE |
| courses | 24 | 6 per department |
| students | 400 | split into 4 fragments: `students_cse`, `students_eee`, `students_civil`, `students_textile` |
| enrollments | 2,000 | 5 courses per student |
| grades | 1,943 | some grades not yet submitted |
| attendance | 24,000 | 12 classes per course |

## Data cleaning (pandas)

The raw export has the same kinds of mistakes a real one would. `clean_and_load.py` fixes each one and logs it in `reports/data_quality_log.csv`:

| Problem | Rows | Action |
|---|---|---|
| Exact duplicate student rows | 12 | removed |
| Inconsistent department names (`cse`, ` CSE `, `E.E.E`) | 289 | standardised |
| Mixed gender labels (`male`, `M`, `F`) | 237 | standardised to M/F |
| Missing or invalid e-mail | 18 | set to NULL and listed for follow-up |
| Phone numbers in `+880` format | 46 | converted to `01XXXXXXXXX` |
| Enrollments / grades for students that do not exist | 6 | removed |
| Badly typed grades (`b+ `) / invalid grade (`Z`) | 71 | standardised / removed |
| Mixed attendance labels (`P`, `present`, `A`) | 16,101 | standardised to Present/Absent |

After loading, `sql/03_data_quality_checks.sql` runs 6 integrity checks (orphan records, cross-department enrollments, IDs in two fragments, and so on). All return 0.

## SQL analysis (`sql/02_analysis_queries.sql`)

| # | Question | SQL used |
|---|---|---|
| Q1, Q2 | How many students are in each fragment? | `GROUP BY tableoid`, `UNION ALL` across fragments |
| Q3 | Full transcript for one student | 4-table `JOIN` |
| Q4 | Top 10 students by credit-weighted CGPA | `JOIN`, `GROUP BY`, aggregate maths |
| Q5 | Average CGPA and pass rate per department | CTE, `GROUP BY`, `BOOL_AND` |
| Q6 | Courses with a fail rate above 10% | `GROUP BY` + `HAVING` |
| Q7 | Students above their department's average | correlated subquery |
| Q8 | Top 3 students in each department | window function `RANK() OVER (PARTITION BY …)` |
| Q9 | Does attendance change results? | CTE, `CASE`, `GROUP BY` |
| Q10 | At-risk students | multi-table `JOIN` with filters |

## Key findings

- Students with below 75% attendance in a course had a 20.6% fail rate, against 1.0% for students at 75% or above. Their average grade point was 2.01 against 3.16.
- 207 course results are at risk (attendance below 75% and grade point under 2.50). Those students are the ones to contact first.
- EEE had the highest average CGPA (3.00) and CIVIL the lowest (2.81). Two CIVIL courses, Structural Analysis and Engineering Mechanics, had fail rates above 10%.

## Excel report (`reports/StuSync_Report.xlsx`)

| Sheet | Contents |
|---|---|
| Summary | headline numbers calculated with live Excel formulas (`COUNTIFS`, `AVERAGEIFS`, `COUNTA`) |
| Dept_Summary | CGPA and pass rate per department, with chart |
| Attendance_vs_Grade | results by attendance band, with chart |
| At_Risk_Students | filterable list of at-risk results |
| Data_Quality_Log | every cleaning issue and the action taken |
| Results_Data | one row per student-course result: the source for pivot tables |

## Power BI dashboard (`powerbi/`)

![StuSync Power BI dashboard](powerbi/dashboard.png)

A one-page interactive dashboard built in Power BI Desktop on two reporting views (`sql/04_powerbi_views.sql`):

- KPI cards: students, credit-weighted CGPA, fail rate, at-risk results, average attendance
- CGPA by department, fail rate by attendance band, attendance vs CGPA scatter, at-risk student table
- A department slicer that filters every visual at once
- DAX measures (`DIVIDE`, `CALCULATE`, `SUMX`, `DISTINCTCOUNT`) in `powerbi/DAX_measures.txt` and a custom theme in `powerbi/StuSync_theme.json`

## How to run

1. Install PostgreSQL 16, which comes with pgAdmin (<https://www.postgresql.org/download/>), and Python 3.10 or newer.

2. Create a database called `stusync`. In pgAdmin, right-click *Databases* > *Create*, or run:
```sql
CREATE DATABASE stusync;
```

3. Install the Python packages:
```bash
pip install -r requirements.txt
```

4. Point the scripts at your database, using the password you chose while installing PostgreSQL:
```bash
# Windows (Command Prompt)
set DATABASE_URL=postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5432/stusync
# macOS / Linux
export DATABASE_URL=postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5432/stusync
```

5. Run the pipeline:
```bash
python scripts/generate_data.py      # create the raw CSVs
python scripts/clean_and_load.py     # clean, log issues, build schema, load PostgreSQL
python scripts/export_report.py      # run queries and build the Excel report
```

6. Open `sql/02_analysis_queries.sql` and `sql/03_data_quality_checks.sql` in pgAdmin's Query Tool and run the queries one at a time.

For a hosted database such as Neon, skip step 2 and put Neon's connection string in `DATABASE_URL`. The AI agent has its own setup steps in [ai-agent/README.md](ai-agent/README.md).

## Design note: why the fragments have no foreign keys to `students`

In PostgreSQL the partition key (`dept_name`) has to be part of a partitioned table's primary key, so `students` uses `(student_id, dept_name)`. That means `enrollments`, `grades` and `attendance` can't have a plain foreign key to `student_id`, so I check referential integrity with SQL instead (`sql/03_data_quality_checks.sql`). A real distributed database has the same problem, because a foreign key can't easily point across fragments stored on different sites.

## Project structure

```
stusync-sql-analytics/
├── data/
│   ├── raw/            # generated messy CSVs
│   └── clean/          # cleaned CSVs
├── reports/
│   ├── StuSync_Report.xlsx
│   └── data_quality_log.csv
├── scripts/
│   ├── generate_data.py
│   ├── clean_and_load.py
│   └── export_report.py
├── sql/
│   ├── 01_schema.sql
│   ├── 02_analysis_queries.sql
│   ├── 03_data_quality_checks.sql
│   └── 04_powerbi_views.sql
├── powerbi/
│   ├── StuSync_Dashboard.pbix
│   ├── dashboard.png
│   ├── DAX_measures.txt
│   ├── StuSync_theme.json
│   └── data/           # CSV copies of the two views
├── ai-agent/           # AI agent and Streamlit app (own README)
├── requirements.txt
└── README.md
```

## Tools

PostgreSQL (Neon) · SQL · Python · pandas · SQLAlchemy · Excel (openpyxl) · Power BI (DAX) · Gemini API · Streamlit · Git