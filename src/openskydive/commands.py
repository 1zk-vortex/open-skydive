"""Line-command grammar. One command per line; each runs as soon as it is complete.

    move X Y          click X Y [left|right|middle]     double X Y
    drag X1 Y1 X2 Y2  scroll X Y DX DY                  type "text"
    press KEY[+KEY]   wait MS                           open "App"
    say "reply"       done "summary"

Coordinates are screenshot pixels. The parser is lenient with what models write:
bullets, numbering, backticks, code fences, commas, `click(10, 20)`, smart quotes.
Prose lines that do not start with a verb are collected in `LineParser.prose`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

ALIASES = {
    "doubleclick": "double", "double_click": "double", "dblclick": "double",
    "hover": "move", "key": "press", "hotkey": "press", "sleep": "wait",
    "finish": "done", "write": "type",
}
VERBS = {"move", "click", "double", "drag", "scroll", "type", "press", "wait", "open", "say", "done"}
MUTATING = {"click", "double", "drag", "scroll", "type", "press", "open"}
COORD_ARITY = {"move": 2, "click": 2, "double": 2, "drag": 4, "scroll": 4}
STRING_VERBS = {"type", "say", "done", "open"}
MAX_WAIT_MS = 10_000
MAX_TYPE = 2_000
BUTTONS = {"left", "right", "middle"}
MODIFIERS = {"cmd", "command", "ctrl", "control", "alt", "option", "shift", "fn"}
_KEY_ALIASES = {"cmd": "command", "control": "ctrl", "option": "alt", "return": "enter",
                "esc": "escape", "del": "delete", "pgup": "pageup", "pgdn": "pagedown"}


class ParseError(ValueError):
    pass


@dataclass
class Command:
    verb: str
    args: tuple = ()
    text: str = ""
    button: str = "left"
    raw: str = ""

    def describe(self) -> str:
        if self.verb in STRING_VERBS:
            return f'{self.verb} "{self.text}"'
        if self.verb == "press":
            return "press " + "+".join(self.args)
        extra = f" {self.button}" if self.verb == "click" and self.button != "left" else ""
        return f"{self.verb} " + " ".join(str(a) for a in self.args) + extra

    @property
    def mutating(self) -> bool:
        return self.verb in MUTATING


def normalize_key(k: str) -> str:
    k = k.strip().lower()
    return _KEY_ALIASES.get(k, k)


def _unquote(s: str) -> str:
    s = s.strip().translate(str.maketrans("“”‘’", '""\'\''))
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        s = s[1:-1]
    return (s.replace('\\"', '"').replace("\\n", "\n").replace("\\t", "\t").replace("\\\\", "\\"))


def _clean(line: str) -> str:
    line = re.sub(r"^(?:[-*•]\s+|\d+[.)]\s+)", "", line.strip())
    line = line.strip().strip("`").strip()
    # click(10, 20) -> click 10 20
    m = re.match(r"^(\w+)\((.*)\)$", line)
    if m and m.group(1).lower() in VERBS | set(ALIASES):
        line = f"{m.group(1)} {m.group(2)}"
    return line.strip()


def parse_line(line: str) -> Command | None:
    """Parse one line. None for prose/blank/fence; ParseError for a bad command."""
    raw = line
    line = _clean(line)
    if not line or line.startswith("```"):
        return None
    head, _, rest = line.partition(" ")
    verb = head.lower().rstrip(":")
    verb = ALIASES.get(verb, verb)
    if verb not in VERBS:
        return None
    rest = rest.strip()
    if verb in STRING_VERBS:
        text = _unquote(rest)
        if verb == "type" and len(text) > MAX_TYPE:
            raise ParseError("type text too long")
        if not text and verb in {"type", "open"}:
            raise ParseError(f"{verb} needs text")
        return Command(verb, text=text, raw=raw)
    if verb == "press":
        keys = [normalize_key(k) for k in re.split(r"\s*\+\s*|\s+", rest.strip('"\'')) if k]
        if not keys:
            raise ParseError("press needs a key")
        return Command(verb, args=tuple(keys), raw=raw)
    if verb == "wait":
        n = re.match(r"^(\d+)", rest)
        if not n:
            raise ParseError("wait needs milliseconds")
        return Command(verb, args=(min(int(n.group(1)), MAX_WAIT_MS),), raw=raw)
    toks = [t for t in re.split(r"[\s,]+", rest) if t]
    nums: list[int] = []
    button = "left"
    for t in toks:
        if t.lower() in BUTTONS:
            button = t.lower()
        elif re.fullmatch(r"-?\d+(\.\d+)?", t):
            nums.append(int(float(t)))
        elif re.fullmatch(r"x\d+", t.lower()):
            continue
        else:
            raise ParseError(f"bad argument {t!r}")
    if len(nums) != COORD_ARITY[verb]:
        raise ParseError(f"{verb} needs {COORD_ARITY[verb]} numbers")
    return Command(verb, args=tuple(nums), button=button, raw=raw)


@dataclass
class LineParser:
    """Feed streamed text; get complete commands as soon as each newline arrives."""
    buf: str = ""
    prose: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def feed(self, chunk: str) -> list[Command]:
        self.buf += chunk
        out: list[Command] = []
        while "\n" in self.buf:
            line, self.buf = self.buf.split("\n", 1)
            out.extend(self._one(line))
        return out

    def flush(self) -> list[Command]:
        line, self.buf = self.buf, ""
        return self._one(line)

    def _one(self, line: str) -> list[Command]:
        try:
            c = parse_line(line)
        except ParseError as e:
            self.errors.append(f"{line.strip()!r}: {e}")
            return []
        if c is None:
            if line.strip():
                self.prose.append(line.strip())
            return []
        return [c]
