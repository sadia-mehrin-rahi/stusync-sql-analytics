"""Chat with the agent in the terminal and watch each step."""
from agent.loop import run_agent

history = []
print("StuSync AI Analyst. Type 'exit' to quit.\n")
while True:
    q = input("You: ").strip()
    if not q:
        continue
    if q.lower() in {"exit", "quit"}:
        break
    try:
        answer, steps, history = run_agent(q, history)
    except Exception as e:
        print(f"\n[error] {e}\n")
        continue
    for i, s in enumerate(steps, 1):
        print(f"  [step {i}] {s['tool']} {s['args']}")
    print(f"\nAgent: {answer}\n")
