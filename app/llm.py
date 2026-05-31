"""Swappable LLM provider layer.

One interface, two backends:
  - Ollama  -> runs a model locally. 100% free, no signup, works offline.
  - Groq    -> cloud free tier, much higher quality, for the public demo.

Flip between them with the LLM_PROVIDER env var. Everything downstream
(the analyzer, the routes) only ever calls `complete_json()` and never
needs to know which engine is behind it.
"""

from __future__ import annotations

import json
from typing import Any

import httpx

from .config import settings


class LLMError(RuntimeError):
    """Raised when the model call fails or returns unusable output."""


def _extract_json(text: str) -> dict[str, Any]:
    """Pull the first JSON object out of a model response.

    Small local models sometimes wrap JSON in prose or ```json fences,
    so we locate the outermost braces rather than trusting the whole string.
    """
    text = text.strip()
    if text.startswith("```"):
        # strip ``` or ```json fences
        text = text.split("```", 2)[1] if text.count("```") >= 2 else text
        if text.lstrip().lower().startswith("json"):
            text = text.lstrip()[4:]
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise LLMError("Model did not return JSON.")
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise LLMError(f"Model returned invalid JSON: {exc}") from exc


async def _complete_ollama(system: str, user: str) -> dict[str, Any]:
    url = f"{settings.ollama_base_url}/api/chat"
    payload = {
        "model": settings.ollama_model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "stream": False,
        "format": "json",          # ask Ollama to constrain output to JSON
        "options": {
            "temperature": 0.4,
            "num_predict": 900,     # cap output so a small model can't run away
            "num_ctx": 4096,        # enough for our trimmed prompt + response
        },
    }
    # Local CPU inference is slow; allow a generous ceiling. The cloud path
    # (Groq) is near-instant — this timeout only protects the local default.
    timeout = httpx.Timeout(360.0, connect=10.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        try:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
        except httpx.ConnectError as exc:
            raise LLMError(
                "Could not reach Ollama. Is it running? Start it with `ollama "
                f"serve` and make sure the model is pulled: `ollama pull "
                f"{settings.ollama_model}`."
            ) from exc
        except httpx.ReadTimeout as exc:
            raise LLMError(
                "The local model took too long to respond. Try a smaller model "
                "(e.g. `ollama pull qwen2.5:1.5b` and set OLLAMA_MODEL), or "
                "switch to the fast cloud engine by setting LLM_PROVIDER=groq."
            ) from exc
        except httpx.HTTPError as exc:
            raise LLMError(f"Ollama request failed: {exc}") from exc
    content = resp.json().get("message", {}).get("content", "")
    return _extract_json(content)


async def _complete_groq(system: str, user: str) -> dict[str, Any]:
    if not settings.groq_api_key:
        raise LLMError(
            "LLM_PROVIDER=groq but GROQ_API_KEY is empty. Get a free key at "
            "https://console.groq.com and add it to your .env."
        )
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {"Authorization": f"Bearer {settings.groq_api_key}"}
    payload = {
        "model": settings.groq_model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.4,
        "response_format": {"type": "json_object"},
    }
    async with httpx.AsyncClient(timeout=120) as client:
        try:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise LLMError(f"Groq request failed: {exc}") from exc
    content = resp.json()["choices"][0]["message"]["content"]
    return _extract_json(content)


async def complete_json(system: str, user: str) -> dict[str, Any]:
    """Send a prompt to the active provider and return parsed JSON."""
    if settings.provider == "groq":
        return await _complete_groq(system, user)
    return await _complete_ollama(system, user)
