"""Executor: turns commands into real mouse/keyboard events (pyautogui), or prints them (dry-run)."""
from __future__ import annotations

import subprocess
import sys
import time

from .capture import Frame
from .commands import Command


class DryExecutor:
    def run(self, cmd: Command, frame: Frame | None) -> str:
        if frame and cmd.verb in {"move", "click", "double", "scroll", "drag"}:
            x, y = frame.to_screen(cmd.args[0], cmd.args[1])
            return f"would {cmd.describe()}  -> screen ({x},{y})"
        return f"would {cmd.describe()}"


class LiveExecutor:
    def __init__(self) -> None:
        try:
            import pyautogui
        except ImportError as e:  # pragma: no cover
            raise SystemExit('Live mode needs: pip install "open-skydive[act]"') from e
        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0.03
        self.pg = pyautogui

    def run(self, cmd: Command, frame: Frame | None) -> str:
        pg, a = self.pg, cmd.args
        sc = frame.to_screen if frame else (lambda x, y: (x, y))
        v = cmd.verb
        if v == "move":
            pg.moveTo(*sc(a[0], a[1]), duration=0.15)
        elif v == "click":
            pg.click(*sc(a[0], a[1]), button=cmd.button)
        elif v == "double":
            pg.doubleClick(*sc(a[0], a[1]))
        elif v == "drag":
            x1, y1 = sc(a[0], a[1]); x2, y2 = sc(a[2], a[3])
            pg.moveTo(x1, y1); pg.dragTo(x2, y2, duration=0.3, button="left")
        elif v == "scroll":
            pg.moveTo(*sc(a[0], a[1]))
            pg.scroll(-a[3]); pg.hscroll(a[2])
        elif v == "type":
            pg.write(cmd.text, interval=0.01) if cmd.text.isascii() else _paste(cmd.text, pg)
        elif v == "press":
            pg.hotkey(*a) if len(a) > 1 else pg.press(a[0])
        elif v == "wait":
            time.sleep(a[0] / 1000)
        elif v == "open":
            _open(cmd.text)
        return "ok"


def _paste(text: str, pg) -> None:
    if sys.platform == "darwin":
        subprocess.run(["pbcopy"], input=text.encode(), check=True)
        pg.hotkey("command", "v")


def _open(name: str) -> None:
    if sys.platform == "darwin":
        subprocess.run(["open", "-a", name] if "/" not in name else ["open", name], check=False)
    elif sys.platform.startswith("linux"):
        subprocess.Popen(["xdg-open", name])
    else:
        subprocess.Popen(["cmd", "/c", "start", "", name])
