"""The agent loop: ask Gemini, run the tools it picks, send results back, repeat."""
import os

from google import genai
from google.genai import types

from agent.prompts import SYSTEM_PROMPT
from agent.tools import LAST_CHARTS, LAST_FILES, TOOLS, TOOL_MAP

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
MAX_STEPS = 6

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

config = types.GenerateContentConfig(
    system_instruction=SYSTEM_PROMPT,
    tools=TOOLS,
    # We run the tools ourselves so every step can be logged and shown
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    temperature=0,
)


def run_agent(question: str, history: list | None = None):
    """Returns (answer, steps, history). Pass history back in for follow-up questions."""
    contents = list(history or [])
    contents.append(types.Content(role="user", parts=[types.Part(text=question)]))
    steps = []
    LAST_CHARTS.clear()  # charts and files from this turn only
    LAST_FILES.clear()

    for _ in range(MAX_STEPS):
        response = client.models.generate_content(model=MODEL, contents=contents, config=config)
        calls = response.function_calls

        if not calls:  # no more tools needed: this is the final answer
            contents.append(response.candidates[0].content)
            return response.text, steps, contents

        contents.append(response.candidates[0].content)
        result_parts = []
        for call in calls:
            args = dict(call.args or {})
            result = TOOL_MAP[call.name](**args)
            steps.append({"tool": call.name, "args": args, "result": result[:1500]})
            result_parts.append(
                types.Part.from_function_response(name=call.name, response={"result": result})
            )
        contents.append(types.Content(role="user", parts=result_parts))

    return "Stopped: reached the step limit without a final answer.", steps, contents
