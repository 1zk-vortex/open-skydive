from openskydive import instant, providers
from openskydive.commands import LineParser, ParseError, parse_line
from openskydive.executor import DryExecutor
from openskydive.loop import run_task
from openskydive.capture import Frame
from openskydive.safety import gate
import pytest


def test_lenient_parse():
    assert parse_line("- `click(10, 20)`").args == (10, 20)
    assert parse_line("1. right click".replace("right click", "click 5 6 right")).button == "right"
    assert parse_line("press Cmd+T").args == ("command", "t")
    assert parse_line("Let me think") is None
    assert parse_line('type “hi there”').text == "hi there"


def test_bad_args():
    with pytest.raises(ParseError):
        parse_line("click 1")


def test_streaming_lines():
    p = LineParser()
    assert p.feed("click 1 2\ncl") == [parse_line("click 1 2")]
    assert p.feed("ick 3 4\n")[0].args == (3, 4)
    assert p.flush() == []


def test_gate():
    assert gate(parse_line('type "sudo rm -rf /"'))[0] is False
    assert gate(parse_line('type "s\\udo ls"'))[0] is False
    ok, note = gate(parse_line("press cmd+backspace"), dry_run=True)
    assert ok and "would ask" in note
    assert gate(parse_line("press cmd+backspace"), dry_run=False, ask=lambda _: False)[0] is False
    assert gate(parse_line("click 1 2"))[0] is True


def test_instant():
    assert instant.match("scroll down", (5, 5))[0].args == (5, 5, 0, 10)
    assert instant.match("next tab", (0, 0))[0].args == ("ctrl", "tab")
    assert instant.match("book me a flight", (0, 0)) is None


def test_demo_run():
    f = Frame("", 100, 100, 2.0, 2.0, "x")
    out = []
    res = run_task("demo", "demo", DryExecutor(), grab=lambda: f, out=out.append)
    assert res == "Demo finished."
    assert any("screen (400,400)" in o for o in out)


def test_split_spec():
    assert providers.split_spec("openrouter:anthropic/claude-haiku-5.5") == ("openrouter", "anthropic/claude-haiku-5.5")
