"""Day 2 test: chat with the agent in the terminal and watch each step."""
from agent.loop import run_agent

history = []
print("StuSync AI Analyst. Type 'exit' to quit.\n")
while True:
    q = input("You: ").strip()
    if q.lower() in {"exit", "quit"}:
        break
    answer, steps, history = run_agent(q, history)
    for i, s in enumerate(steps, 1):
        print(f"  [step {i}] {s['tool']} {s['args']}")
    print(f"\nAgent: {answer}\n")
