SYSTEM = """You control a computer by looking at a screenshot and writing commands, one per line.
Each line runs the moment it is written. Coordinates are pixels in the screenshot you are shown.

Commands:
  move X Y | click X Y [left|right|middle] | double X Y | drag X1 Y1 X2 Y2
  scroll X Y DX DY | type "text" | press KEY[+KEY] (e.g. press cmd+t) | wait MS
  open "App or folder" | say "short spoken reply" | done "summary"

Rules:
- Output ONLY commands, no prose, no code fences.
- Take the smallest sensible next steps; you will be shown a fresh screenshot after each turn.
- Finish with `done "..."` when the request is complete, or `say` to answer a question.
- Never type passwords. Ask the user with `say` instead.
"""


def user_message(request: str, history: list[str], w: int, h: int) -> str:
    past = "\n".join(history[-12:]) or "(nothing yet)"
    return (f"Request: {request}\nScreenshot size: {w}x{h}\nAlready done:\n{past}\n"
            "Write the next commands.")
