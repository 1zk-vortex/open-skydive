"""Esc twice within one second stops everything (needs pynput)."""
from __future__ import annotations

import threading
import time


class KillSwitch:
    def __init__(self) -> None:
        self._stop = threading.Event()
        self._last = 0.0
        self._listener = None

    def start(self) -> bool:
        try:
            from pynput import keyboard
        except ImportError:
            return False

        def on_press(key):
            if key == keyboard.Key.esc:
                now = time.monotonic()
                if now - self._last < 1.0:
                    self._stop.set()
                self._last = now

        self._listener = keyboard.Listener(on_press=on_press)
        self._listener.start()
        return True

    def stopped(self) -> bool:
        return self._stop.is_set()

    def close(self) -> None:
        if self._listener:
            self._listener.stop()
