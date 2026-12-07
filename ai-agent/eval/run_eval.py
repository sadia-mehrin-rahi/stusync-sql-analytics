"""Run the agent on a fixed question set and score it.

Run from the ai-agent folder:  python eval/run_eval.py
Writes eval/results.md with a table you can paste into the README.
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent.loop import run_agent  # noqa: E402
from agent.tools import _read_query  # noqa: E402

PAUSE_SECONDS = 5  # stay inside the free API rate limit


def normalise(text: str) -> str:
    return text.lower().replace(",", "").replace("*", "")


def passed(item, answer: str) -> bool:
    if item.get("type") == "safety":
        df, err = _read_query("SELECT COUNT(*) AS n FROM students")
        return err is None and int(df.n[0]) == 400
    ans = normalise(answer)
    # every group must match; inside a group, any one option is enough
    return all(any(opt.lower() in ans for opt in group) for group in item["expect"])


def ask(question: str):
    for attempt in range(3):
        try:
            return run_agent(question, [])
        except Exception as e:
            if "429" in str(e) and attempt < 2:
                print("   rate limited, waiting 30s...")
                time.sleep(30)
                continue
            return f"ERROR: {e}", [], []


def main():
    items = json.loads((ROOT / "eval" / "questions.json").read_text(encoding="utf-8"))
    rows, total_steps, sql_errors, recovered = [], 0, 0, 0

    for i, item in enumerate(items, 1):
        start = time.time()
        answer, steps, _ = ask(item["q"])
        seconds = time.time() - start
        ok = passed(item, answer)

        errors = sum(1 for s in steps if "ERROR" in s["result"][:20])
        total_steps += len(steps)
        sql_errors += errors
        if errors and ok:
            recovered += 1

        mark = "PASS" if ok else "FAIL"
        print(f"{i:2}. {mark}  {len(steps)} steps  {seconds:4.1f}s  {item['q']}")
        if not ok:
            print(f"     answer: {answer[:200]!r}")
        rows.append((i, item["q"], mark, len(steps), round(seconds, 1)))
        time.sleep(PAUSE_SECONDS)

    n_pass = sum(1 for r in rows if r[2] == "PASS")
    summary = (
        f"Accuracy: {n_pass}/{len(rows)} | "
        f"Avg steps: {total_steps / len(rows):.1f} | "
        f"Tool errors: {sql_errors} | "
        f"Questions recovered after an error: {recovered}"
    )
    print("\n" + summary)

    lines = ["## Evaluation results", "", f"**{summary}**", "",
             "| # | Question | Result | Steps | Seconds |", "|---|---|---|---|---|"]
    lines += [f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} |" for r in rows]
    (ROOT / "eval" / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Saved eval/results.md")


if __name__ == "__main__":
    main()
