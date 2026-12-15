"""openskydive CLI: run, demo, doctor."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import __version__, providers
from .executor import DryExecutor, LiveExecutor
from .killswitch import KillSwitch
from .loop import run_task


def _ask(prompt: str) -> bool:
    try:
        return input(f"Allow? {prompt} [y/N] ").strip().lower() in {"y", "yes"}
    except EOFError:
        return False


def cmd_run(a) -> int:
    request = a.text
    if a.voice:
        from . import voice
        print("Listening for 6 seconds...")
        request = voice.transcribe(voice.record(), a.stt_language)
        print(f"Heard: {request}")
    if not request:
        print("Give --text or --voice.", file=sys.stderr)
        return 2
    live = a.live
    if live:
        if not _ask(f"Open Skydive will control your mouse and keyboard to: {request!r}."):
            return 1
        ks = KillSwitch()
        if not ks.start():
            print('--live refuses to start without the Esc-twice kill switch: pip install "open-skydive[act]"',
                  file=sys.stderr)
            return 1
        executor, stop = LiveExecutor(), ks.stopped
        print("Press Esc twice to stop.")
    else:
        executor, stop, ks = DryExecutor(), (lambda: False), None
        print("Dry run: nothing will be clicked. Pass --live to act.")
    say = None
    if a.speak:
        from . import voice
        say = voice.speak
    try:
        res = run_task(request, a.provider, executor, dry_run=not live, max_turns=a.max_turns,
                       confirmations=not a.no_confirm, ask=_ask, say=say, stop=stop,
                       log_dir=Path(a.log_dir) if a.log_dir else None)
    except providers.ProviderError as e:
        print(f"Model error: {e}", file=sys.stderr)
        return 1
    finally:
        if ks:
            ks.close()
    print(f"Result: {res}")
    return 0


def cmd_doctor(a) -> int:
    env = providers.key_env(a.provider)
    print(f"Open Skydive {__version__}  python {sys.version.split()[0]}  {sys.platform}")
    print(f"provider: {a.provider}  key {env or '(none needed)'}: "
          f"{'set' if env is None or os.environ.get(env) else 'MISSING'}")
    for mod, extra in [("mss", ""), ("PIL", ""), ("pyautogui", "act"), ("pynput", "act"), ("sounddevice", "voice")]:
        try:
            __import__(mod); ok = "ok"
        except ImportError:
            ok = f'missing (pip install "open-skydive[{extra}]")' if extra else "missing"
        print(f"  {mod}: {ok}")
    if sys.platform == "darwin":
        print("macOS: grant Screen Recording, Accessibility and Input Monitoring to your terminal "
              "(System Settings > Privacy & Security).")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="openskydive", description="Talk, it clicks.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run a task (dry-run unless --live)")
    r.add_argument("--text"); r.add_argument("--voice", action="store_true")
    r.add_argument("--provider", default=os.environ.get("OPENSKYDIVE_PROVIDER", "anthropic:claude-sonnet-5-5"))
    r.add_argument("--live", action="store_true"); r.add_argument("--speak", action="store_true")
    r.add_argument("--no-confirm", action="store_true"); r.add_argument("--max-turns", type=int, default=8)
    r.add_argument("--stt-language"); r.add_argument("--log-dir", default="runs")
    r.set_defaults(fn=cmd_run)
    d = sub.add_parser("demo", help="scripted dry run, no key needed")
    d.set_defaults(fn=lambda a: cmd_run(argparse.Namespace(
        text="demo", voice=False, provider="demo", live=False, speak=False, no_confirm=False,
        max_turns=2, stt_language=None, log_dir=None)))
    dr = sub.add_parser("doctor", help="check setup")
    dr.add_argument("--provider", default=os.environ.get("OPENSKYDIVE_PROVIDER", "anthropic:claude-sonnet-5-5"))
    dr.set_defaults(fn=cmd_doctor)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
