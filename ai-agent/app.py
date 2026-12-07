"""Streamlit chat UI for StuSync AI Analyst."""
import os

import streamlit as st

st.set_page_config(page_title="StuSync AI Analyst", page_icon="📊", layout="wide")

# On Streamlit Cloud the keys come from st.secrets; locally from environment variables
for key in ("DATABASE_URL", "GEMINI_API_KEY", "GEMINI_MODEL"):
    if key not in os.environ:
        try:
            os.environ[key] = st.secrets[key]
        except Exception:
            pass

missing = [k for k in ("DATABASE_URL", "GEMINI_API_KEY") if not os.environ.get(k)]
if missing:
    st.error(f"Missing settings: {', '.join(missing)}. Set them as environment variables or in Streamlit secrets.")
    st.stop()

from agent.loop import run_agent  # noqa: E402  (needs the env vars above)
from agent.tools import LAST_CHARTS, LAST_FILES  # noqa: E402

MAX_QUESTIONS = 25  # per visitor session, to protect the free API quota

EXAMPLES = [
    "How many students are in each department?",
    "Show a bar chart of average CGPA by department",
    "Does attendance affect results? Show it as a chart",
    "Which courses have a fail rate above 10%?",
    "Make an Excel report of at-risk course results",
    "Draft an email to the CIVIL department advisor about their at-risk students",
]

st.session_state.setdefault("messages", [])
st.session_state.setdefault("history", [])
st.session_state.setdefault("asked", 0)


def render(msg, idx):
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        for fig in msg.get("charts", []):
            st.plotly_chart(fig, key=f"chart_{idx}_{id(fig)}")
        for j, path in enumerate(msg.get("files", [])):
            if os.path.exists(path):
                with open(path, "rb") as f:
                    st.download_button(
                        f"Download {os.path.basename(path)}", f.read(),
                        file_name=os.path.basename(path), key=f"file_{idx}_{j}",
                    )
        steps = msg.get("steps", [])
        if steps:
            with st.expander(f"Show the steps ({len(steps)})"):
                for i, s in enumerate(steps, 1):
                    st.markdown(f"**Step {i}: `{s['tool']}`**")
                    args = dict(s["args"])
                    query = args.pop("query", None)
                    if query:
                        st.code(query, language="sql")
                    if args:
                        st.json(args)
                    st.text(s["result"][:600])


# ---------- sidebar ----------
with st.sidebar:
    st.subheader("Example questions")
    for ex in EXAMPLES:
        if st.button(ex):
            st.session_state.pending = ex
    if st.button("Clear chat"):
        st.session_state.messages = []
        st.session_state.history = []
        st.rerun()
    st.markdown("---")
    st.caption(
        "The data is synthetic: 400 students across CSE, EEE, Civil and Textile, "
        "rebuilt from my Distributed Database course project. The agent connects "
        "with a read-only database user, so it can't change anything."
    )
    st.caption(
        "Made by Sadia Mehrin Rahi · "
        "[GitHub](https://github.com/sadia-mehrin-rahi/stusync-sql-analytics)"
    )

# ---------- main ----------
st.title("StuSync AI Analyst")
st.caption(
    "Ask about students, grades or attendance. The agent writes and runs the SQL itself, "
    "and can turn the answer into a chart, an Excel file or an email draft."
)

for idx, msg in enumerate(st.session_state.messages):
    render(msg, idx)

question = st.chat_input("e.g. Which courses have the most fails?")
if not question:
    question = st.session_state.pop("pending", None)

if question:
    user_msg = {"role": "user", "content": question}
    st.session_state.messages.append(user_msg)
    render(user_msg, len(st.session_state.messages) - 1)

    if st.session_state.asked >= MAX_QUESTIONS:
        bot = {"role": "assistant", "content": "You've reached the question limit for this visit. Refresh the page to start over."}
    else:
        st.session_state.asked += 1
        with st.spinner("Running queries..."):
            try:
                answer, steps, st.session_state.history = run_agent(question, st.session_state.history)
                bot = {"role": "assistant", "content": answer, "steps": steps,
                       "charts": list(LAST_CHARTS), "files": [str(p) for p in LAST_FILES]}
            except Exception as e:
                text = str(e)
                if "429" in text or "RESOURCE_EXHAUSTED" in text:
                    text = "The free Gemini quota ran out. Try again in a minute."
                else:
                    text = f"Something went wrong: {text[:300]}"
                bot = {"role": "assistant", "content": text}

    st.session_state.messages.append(bot)
    render(bot, len(st.session_state.messages) - 1)