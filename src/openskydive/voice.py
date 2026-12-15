"""Voice: record from the mic, transcribe with any OpenAI-compatible endpoint, speak replies locally."""
from __future__ import annotations

import io
import os
import subprocess
import sys
import wave

import httpx


def record(seconds: float = 6.0, rate: int = 16000) -> bytes:
    try:
        import sounddevice as sd
    except ImportError as e:
        raise SystemExit('Voice needs: pip install "open-skydive[voice]"') from e
    audio = sd.rec(int(seconds * rate), samplerate=rate, channels=1, dtype="int16")
    sd.wait()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(audio.tobytes())
    return buf.getvalue()


def transcribe(wav: bytes, language: str | None = None) -> str:
    """Uses OPENAI_BASE_URL/OPENAI_API_KEY (works with OpenAI or a local whisper server)."""
    base = os.environ.get("STT_BASE_URL", os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1"))
    key = os.environ.get("OPENAI_API_KEY", "")
    data = {"model": os.environ.get("STT_MODEL", "whisper-1")}
    if language:
        data["language"] = language
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    r = httpx.post(f"{base}/audio/transcriptions", data=data, headers=headers,
                   files={"file": ("a.wav", wav, "audio/wav")}, timeout=60)
    r.raise_for_status()
    return r.json().get("text", "").strip()


def speak(text: str) -> subprocess.Popen | None:
    """Spoken replies on-device: `say` on macOS, `espeak` on Linux."""
    cmd = ["say", text] if sys.platform == "darwin" else ["espeak", text] if sys.platform.startswith("linux") else None
    if not cmd:
        return None
    try:
        return subprocess.Popen(cmd)
    except FileNotFoundError:
        return None
