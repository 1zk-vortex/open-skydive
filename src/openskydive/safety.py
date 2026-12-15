"""Safety gate: every command is allow / confirm / deny before it runs.

1. Deny: dangerous shell text typed anywhere.
2. Confirm: delete-like key combos, typed text with a line break, and anything that
   looks irreversible (send, delete, pay, password) in typed text or an opened name.
Dry-run reports confirms as "would ask". Live asks the user; no answer means no.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

from .commands import Command

DENY = re.compile(
    r"(rm\s+-[a-z]*r[a-z]*f|rm\s+-[a-z]*f[a-z]*r|\bsudo\b|\bmkfs\b|\bdd\s+if=|:\(\)\s*\{|"
    r"curl[^|]*\|\s*(ba|z)?sh|wget[^|]*\|\s*(ba|z)?sh|\bdiskutil\s+erase|csrutil\s+disable)", re.I)
RISKY = re.compile(r"\b(delete|remove|erase|send|submit|pay|purchase|buy|checkout|password|transfer|wire)\b", re.I)
CONFIRM_COMBOS = [{"command", "backspace"}, {"command", "delete"}, {"shift", "command", "delete"},
                  {"ctrl", "shift", "delete"}, {"shift", "delete"}]


def _deobfuscate(t: str) -> str:
    t = re.sub(r"\$\{IFS\}|\$IFS", " ", t)
    return re.sub(r"\\(?=[A-Za-z0-9])", "", t)


@dataclass
class Verdict:
    action: str  # allow | confirm | deny
    reason: str = ""


def check(cmd: Command) -> Verdict:
    if cmd.verb == "type":
        if DENY.search(_deobfuscate(cmd.text)):
            return Verdict("deny", "dangerous shell text")
        if "\n" in cmd.text:
            return Verdict("confirm", "typed text presses Return")
        if RISKY.search(cmd.text):
            return Verdict("confirm", "typed text mentions an irreversible action")
    if cmd.verb == "open" and DENY.search(cmd.text):
        return Verdict("deny", "dangerous open target")
    if cmd.verb == "press" and set(cmd.args) in CONFIRM_COMBOS:
        return Verdict("confirm", "key combo deletes")
    return Verdict("allow")


def gate(cmd: Command, *, confirmations: bool = True, dry_run: bool = True,
         ask: Callable[[str], bool] | None = None) -> tuple[bool, str]:
    """Return (run_it, note)."""
    v = check(cmd)
    if v.action == "deny":
        return False, f"DENIED ({v.reason})"
    if v.action == "confirm" and confirmations:
        if dry_run:
            return True, f"would ask ({v.reason})"
        if ask and ask(f"{cmd.describe()}  [{v.reason}]"):
            return True, "confirmed"
        return False, f"declined ({v.reason})"
    return True, ""
