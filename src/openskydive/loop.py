"""Agent loop: capture -> plan (streamed) -> gate -> execute each line as it arrives -> repeat."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Callable

from . import capture, instant, providers
from .commands import Command, LineParser
from .prompt import SYSTEM, user_message
from .safety import gate


def run_task(request: str, provider: str, executor, *, dry_run: bool = True, max_turns: int = 8,
             confirmations: bool = True, ask: Callable[[str], bool] | None = None,
             say: Callable[[str], None] | None = None, out: Callable[[str], None] = print,
             stop=lambda: False, grab=capture.grab, log_dir: Path | None = None) -> str:
    history: list[str] = []
    summary = ""
    log = None
    if log_dir:
        log_dir.mkdir(parents=True, exist_ok=True)
        log = (log_dir / f"{int(time.time())}.jsonl").open("a")

    def execute(cmd: Command, frame) -> bool:
        """Run one command through the gate. Returns True if the task is finished."""
        nonlocal summary
        if cmd.verb in {"say", "done"}:
            out(f"  {cmd.verb}: {cmd.text}")
            if cmd.verb == "say" and say:
                say(cmd.text)
            if cmd.verb == "done":
                summary = cmd.text
            return cmd.verb == "done"
        ok, note = gate(cmd, confirmations=confirmations, dry_run=dry_run, ask=ask)
        if not ok:
            out(f"  {cmd.describe()}  {note}")
            history.append(f"{cmd.describe()} -> {note}")
            return False
        result = executor.run(cmd, frame)
        out(f"  {result}" + (f"  [{note}]" if note else ""))
        history.append(f"{cmd.describe()} -> {result}")
        if log:
            log.write(json.dumps({"t": time.time(), "cmd": cmd.describe(), "result": result}) + "\n")
        return False

    try:
        frame = grab()
        quick = instant.match(request, (frame.width // 2, frame.height // 2))
        if quick:
            out("instant command (no model)")
            for c in quick:
                execute(c, frame)
            return "instant"
        for turn in range(max_turns):
            if stop():
                return "stopped"
            frame = grab() if turn else frame
            out(f"turn {turn + 1}")
            parser = LineParser()
            finished = False
            for chunk in providers.stream(provider, SYSTEM, user_message(request, history, frame.width, frame.height),
                                          frame.jpeg_b64):
                for c in parser.feed(chunk):
                    if stop():
                        return "stopped"
                    if execute(c, frame):
                        finished = True
                        break
                if finished:
                    break
            if not finished:
                for c in parser.flush():
                    if execute(c, frame):
                        finished = True
            for e in parser.errors:
                out(f"  ignored: {e}")
            if finished:
                return summary or "done"
            time.sleep(0.5)  # let the screen settle before the next frame
        return "max turns reached"
    finally:
        if log:
            log.close()
