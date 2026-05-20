import json as _json
import os
import time

import requests
from dotenv import load_dotenv

load_dotenv()

_provider = os.getenv("LLM_PROVIDER", "ollama")
_model = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
_api_key = ""
_ollama_url = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")

PROVIDER_DEFAULTS = {
    "ollama": "qwen2.5:7b",
    "openai": "gpt-4o-mini",
    "anthropic": "claude-haiku-4-5-20251001",
    "groq": "llama-3.3-70b-versatile",
}


def configure(provider: str, model: str, api_key: str = "") -> None:
    global _provider, _model, _api_key
    _provider = provider
    _model = model
    _api_key = api_key


def call_llm(prompt: str, max_tokens: int = 2000, temperature: float = 0.3, retries: int = 3) -> str | None:
    for attempt in range(retries):
        try:
            result = _dispatch(prompt, max_tokens, temperature)
            if result:
                return result
        except Exception:
            pass
        if attempt < retries - 1:
            time.sleep(2 ** attempt)
    return None


def call_llm_stream(prompt: str, max_tokens: int = 2000, temperature: float = 0.3):
    """Synchronous generator yielding string tokens."""
    if _provider == "anthropic":
        yield from _stream_anthropic(prompt, max_tokens, temperature)
    elif _provider in ("openai", "groq"):
        yield from _stream_openai_compat(prompt, max_tokens, temperature)
    else:
        yield from _stream_ollama(prompt, max_tokens, temperature)


def _dispatch(prompt, max_tokens, temperature) -> str:
    if _provider == "anthropic":
        return _call_anthropic(prompt, max_tokens, temperature)
    elif _provider in ("openai", "groq"):
        return _call_openai_compat(prompt, max_tokens, temperature)
    else:
        return _call_ollama(prompt, max_tokens, temperature)


# --- Ollama ---

def _call_ollama(prompt, max_tokens, temperature) -> str:
    resp = requests.post(
        _ollama_url,
        json={
            "model": _model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": temperature, "num_predict": max_tokens, "num_ctx": 4096},
        },
        timeout=300,
    )
    return resp.json().get("response", "").strip()


def _stream_ollama(prompt, max_tokens, temperature):
    resp = requests.post(
        _ollama_url,
        json={
            "model": _model,
            "prompt": prompt,
            "stream": True,
            "options": {"temperature": temperature, "num_predict": max_tokens, "num_ctx": 4096},
        },
        stream=True,
        timeout=300,
    )
    for line in resp.iter_lines():
        if not line:
            continue
        try:
            chunk = _json.loads(line)
            token = chunk.get("response", "")
            if token:
                yield token
            if chunk.get("done"):
                break
        except Exception:
            continue


# --- OpenAI / Groq (compatible API) ---

def _openai_base_url() -> str:
    return "https://api.groq.com/openai/v1" if _provider == "groq" else "https://api.openai.com/v1"


def _openai_key() -> str:
    return _api_key or os.getenv(f"{_provider.upper()}_API_KEY", "")


def _call_openai_compat(prompt, max_tokens, temperature) -> str:
    resp = requests.post(
        f"{_openai_base_url()}/chat/completions",
        headers={"Authorization": f"Bearer {_openai_key()}", "Content-Type": "application/json"},
        json={
            "model": _model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": temperature,
        },
        timeout=120,
    )
    return resp.json().get("choices", [{}])[0].get("message", {}).get("content", "").strip()


def _stream_openai_compat(prompt, max_tokens, temperature):
    resp = requests.post(
        f"{_openai_base_url()}/chat/completions",
        headers={"Authorization": f"Bearer {_openai_key()}", "Content-Type": "application/json"},
        json={
            "model": _model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": True,
        },
        stream=True,
        timeout=120,
    )
    for line in resp.iter_lines():
        if not line:
            continue
        text = line.decode("utf-8") if isinstance(line, bytes) else line
        if text.startswith("data: "):
            text = text[6:]
        if text == "[DONE]":
            break
        try:
            token = _json.loads(text).get("choices", [{}])[0].get("delta", {}).get("content", "")
            if token:
                yield token
        except Exception:
            continue


# --- Anthropic ---

def _anthropic_key() -> str:
    return _api_key or os.getenv("ANTHROPIC_API_KEY", "")


def _anthropic_headers() -> dict:
    return {
        "x-api-key": _anthropic_key(),
        "anthropic-version": "2023-06-01",
        "Content-Type": "application/json",
    }


def _call_anthropic(prompt, max_tokens, temperature) -> str:
    resp = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers=_anthropic_headers(),
        json={
            "model": _model,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        },
        timeout=120,
    )
    return resp.json().get("content", [{}])[0].get("text", "").strip()


def _stream_anthropic(prompt, max_tokens, temperature):
    resp = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers=_anthropic_headers(),
        json={
            "model": _model,
            "max_tokens": max_tokens,
            "stream": True,
            "messages": [{"role": "user", "content": prompt}],
        },
        stream=True,
        timeout=120,
    )
    for line in resp.iter_lines():
        if not line:
            continue
        text = line.decode("utf-8") if isinstance(line, bytes) else line
        if text.startswith("data: "):
            text = text[6:]
        try:
            chunk = _json.loads(text)
            if chunk.get("type") == "content_block_delta":
                token = chunk.get("delta", {}).get("text", "")
                if token:
                    yield token
        except Exception:
            continue
