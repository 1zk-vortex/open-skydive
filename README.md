# Open Skydive

**Talk, it clicks.** An open-source, model-agnostic voice-and-screen agent. It looks at your screen, listens (or reads) what you want, and writes one command per line that runs the moment the line is complete.

```
screen (change-gated JPEG) + request ──► planner model ──(streamed lines)──► safety gate ──► executor ──► your computer
                                              ▲                                                  │
                                              └──────────────── fresh frame ◄────────────────────┘
```

Inspired by the architecture of [freefall](https://github.com/walidboulanouar/freefall) (MIT); this is a compact, from-scratch Python implementation.

## Install

```bash
git clone https://github.com/Anil-matcha/open-skydive && cd open-skydive
uv venv && uv pip install -e ".[act,voice,dev]"
openskydive demo        # scripted dry run, no key needed
openskydive doctor      # what is missing
```

macOS: grant Screen Recording, Accessibility and Input Monitoring to your terminal.

## Use

```bash
export ANTHROPIC_API_KEY=...
openskydive run --text "search for Jev in the browser"            # dry run (default): prints what it would do
openskydive run --live --text "search for Jev in the browser"     # real mouse and keyboard, asks first
openskydive run --voice --speak                                    # talk instead of type, spoken replies
```

**Any model**: `--provider vendor:model` with `anthropic`, `openai`, `gemini`, `openrouter`, `ollama`, `lmstudio`, `openai-compatible` (set `OPENAI_BASE_URL`) or `demo`. Plain HTTP, no vendor SDKs.

## Command grammar

```
move X Y     click X Y [left|right|middle]    double X Y    drag X1 Y1 X2 Y2
scroll X Y DX DY    type "text"    press KEY[+KEY]    wait MS    open "App"
say "reply"         done "summary"
```
Coordinates are screenshot pixels; the executor maps them to screen points (Retina aware).

**Instant commands** skip the model: `scroll down [N]`, `next tab`, `zoom in`, `press cmd+t`, `open Safari`, `type hello`.

## Safety

- Dry-run unless `--live`, which asks for confirmation first.
- **Esc twice** stops everything; `--live` refuses to start if it cannot listen for it. pyautogui's corner fail-safe is on.
- Hard-denies dangerous typed shell text (`sudo`, `rm -rf`, pipe-to-shell, with obfuscation undone); asks before delete combos, typed line breaks, and text about sending/paying/deleting.
- Frames go only to the provider you choose; use `ollama:` / `lmstudio:` to stay local. Run logs stay in `runs/`. No telemetry.

## Develop

```bash
pytest -q
```

MIT licensed.
