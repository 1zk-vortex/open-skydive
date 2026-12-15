"""Model adapters: thin HTTP clients, no vendor SDKs.

A provider spec is `vendor:model`: openai, anthropic, gemini, openrouter, ollama,
lmstudio, openai-compatible (set OPENAI_BASE_URL), or `demo` (scripted, no key).
`stream(system, user_text, jpeg_b64)` yields text deltas.
"""
from __future__ import annotations

import json
import os
from typing import Iterator

import httpx

OPENAI_COMPAT = {
    "openai": ("https://api.openai.com/v1", "OPENAI_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    "ollama": ("http://127.0.0.1:11434/v1", None),
    "lmstudio": ("http://127.0.0.1:1234/v1", None),
    "openai-compatible": (os.environ.get("OPENAI_BASE_URL", "http://127.0.0.1:8000/v1"), "OPENAI_API_KEY"),
}


class ProviderError(RuntimeError):
    pass


def split_spec(spec: str) -> tuple[str, str]:
    vendor, _, model = spec.partition(":")
    return vendor.lower(), model


def _key(env: str | None) -> str:
    if env is None:
        return ""
    k = os.environ.get(env, "")
    if not k:
        raise ProviderError(f"{env} is not set")
    return k


def _sse(resp: httpx.Response) -> Iterator[dict]:
    for line in resp.iter_lines():
        if line.startswith("data:"):
            d = line[5:].strip()
            if d and d != "[DONE]":
                try:
                    yield json.loads(d)
                except json.JSONDecodeError:
                    continue


def _check(resp: httpx.Response) -> None:
    if resp.status_code >= 400:
        resp.read()
        raise ProviderError(f"HTTP {resp.status_code}: {resp.text[:300]}")


def stream_openai(vendor: str, model: str, system: str, text: str, img: str | None) -> Iterator[str]:
    base, env = OPENAI_COMPAT[vendor]
    content: list[dict] = [{"type": "text", "text": text}]
    if img:
        content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img}"}})
    body = {"model": model, "stream": True,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}]}
    headers = {"Authorization": f"Bearer {_key(env)}"} if env else {}
    with httpx.stream("POST", f"{base}/chat/completions", json=body, headers=headers, timeout=120) as r:
        _check(r)
        for ev in _sse(r):
            for ch in ev.get("choices", []):
                d = (ch.get("delta") or {}).get("content")
                if d:
                    yield d


def stream_anthropic(model: str, system: str, text: str, img: str | None) -> Iterator[str]:
    content: list[dict] = []
    if img:
        content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": img}})
    content.append({"type": "text", "text": text})
    body = {"model": model, "max_tokens": 1024, "stream": True, "system": system,
            "messages": [{"role": "user", "content": content}]}
    headers = {"x-api-key": _key("ANTHROPIC_API_KEY"), "anthropic-version": "2023-06-01"}
    with httpx.stream("POST", "https://api.anthropic.com/v1/messages", json=body, headers=headers, timeout=120) as r:
        _check(r)
        for ev in _sse(r):
            if ev.get("type") == "content_block_delta":
                d = ev.get("delta", {}).get("text")
                if d:
                    yield d


def stream_gemini(model: str, system: str, text: str, img: str | None) -> Iterator[str]:
    parts: list[dict] = [{"text": text}]
    if img:
        parts.append({"inline_data": {"mime_type": "image/jpeg", "data": img}})
    body = {"system_instruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": parts}]}
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:streamGenerateContent?alt=sse"
    with httpx.stream("POST", url, json=body, headers={"x-goog-api-key": _key("GEMINI_API_KEY")}, timeout=120) as r:
        _check(r)
        for ev in _sse(r):
            for c in ev.get("candidates", []):
                for p in (c.get("content") or {}).get("parts", []):
                    if p.get("text"):
                        yield p["text"]


def stream_demo(system: str, text: str, img: str | None) -> Iterator[str]:
    yield "say \"Demo model: showing where I would act.\"\n"
    yield "move 200 200\nclick 200 200\n"
    yield "type \"hello from Open Skydive\"\n"
    yield "done \"Demo finished.\"\n"


def stream(spec: str, system: str, text: str, img: str | None) -> Iterator[str]:
    vendor, model = split_spec(spec)
    if vendor == "demo":
        return stream_demo(system, text, img)
    if vendor in OPENAI_COMPAT:
        return stream_openai(vendor, model, system, text, img)
    if vendor == "anthropic":
        return stream_anthropic(model, system, text, img)
    if vendor == "gemini":
        return stream_gemini(model, system, text, img)
    raise ProviderError(f"unknown provider {vendor!r}")


def key_env(spec: str) -> str | None:
    vendor, _ = split_spec(spec)
    if vendor in OPENAI_COMPAT:
        return OPENAI_COMPAT[vendor][1]
    return {"anthropic": "ANTHROPIC_API_KEY", "gemini": "GEMINI_API_KEY"}.get(vendor)
