"""Instant commands: common requests that skip the model entirely."""
from __future__ import annotations

import re

from .commands import Command, parse_line

_SCROLL = re.compile(r"^scroll (up|down)(?: (\d+))?( a bit)?$")
_SIMPLE = {
    "next tab": "press ctrl+tab", "previous tab": "press ctrl+shift+tab",
    "zoom in": "press cmd+=", "zoom out": "press cmd+-",
}


def match(request: str, center: tuple[int, int]) -> list[Command] | None:
    r = request.strip().lower().rstrip(".!")
    if r in _SIMPLE:
        return [parse_line(_SIMPLE[r])]
    m = _SCROLL.match(r)
    if m:
        amount = int(m.group(2) or (3 if m.group(3) else 10))
        dy = amount if m.group(1) == "down" else -amount
        return [parse_line(f"scroll {center[0]} {center[1]} 0 {dy}")]
    m = re.match(r"^press ([\w+=\-]+)$", r)
    if m:
        return [parse_line(f"press {m.group(1)}")]
    m = re.match(r'^open (?:the )?(.+?)(?: app| folder)?$', request.strip().rstrip(".!"), re.I)
    if m:
        return [parse_line(f'open "{m.group(1)}"')]
    m = re.match(r'^type (.+)$', request.strip(), re.I)
    if m:
        return [parse_line(f'type "{m.group(1).strip(chr(34))}"')]
    return None
