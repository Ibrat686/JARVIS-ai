"""
jarvis/services/ollama_service.py
Ollama local LLM service.

Handles:
  - checking if Ollama server is running
  - listing installed models
  - auto-installing a preferred model if none found
  - streaming / non-streaming text generation
"""

from __future__ import annotations

import json
import subprocess
from typing import Generator

import requests

from jarvis.config import settings
from jarvis.utils.logger import get_logger

log = get_logger(__name__)

_BASE = settings.OLLAMA_HOST.rstrip("/")
_TIMEOUT = 10  # seconds for health / list calls


# ------------------------------------------------------------------ #
#  Low-level helpers
# ------------------------------------------------------------------ #

def check_ollama_running() -> bool:
    """Return True if the Ollama HTTP server is reachable."""
    try:
        r = requests.get(f"{_BASE}/api/tags", timeout=_TIMEOUT)
        return r.status_code == 200
    except requests.RequestException:
        return False


def list_models() -> list[str]:
    """Return a list of locally installed model names."""
    try:
        r = requests.get(f"{_BASE}/api/tags", timeout=_TIMEOUT)
        r.raise_for_status()
        data = r.json()
        return [m["name"] for m in data.get("models", [])]
    except Exception as exc:
        log.error("Could not list Ollama models: %s", exc)
        return []


def pull_model(model: str, progress_cb=None) -> bool:
    """
    Pull (download) a model from Ollama registry.
    progress_cb(status_str) is called with progress updates if provided.
    Returns True on success.
    """
    log.info("Pulling Ollama model: %s", model)
    try:
        with requests.post(
            f"{_BASE}/api/pull",
            json={"name": model},
            stream=True,
            timeout=600,
        ) as r:
            r.raise_for_status()
            for line in r.iter_lines():
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                    status = obj.get("status", "")
                    if progress_cb:
                        progress_cb(f"{model}: {status}")
                    if obj.get("error"):
                        log.error("Pull error for %s: %s", model, obj["error"])
                        return False
                except json.JSONDecodeError:
                    pass
        log.info("Model pulled successfully: %s", model)
        return True
    except Exception as exc:
        log.error("Failed to pull %s: %s", model, exc)
        return False


def ensure_model_installed(progress_cb=None) -> str | None:
    """
    Ensure at least one supported model is available.
    Returns the name of the model to use, or None on failure.

    Logic:
      1. If OLLAMA_MODEL != "auto", use that directly.
      2. Otherwise scan installed models for preferred ones.
      3. If none found, attempt to pull in preferred order.
    """
    configured = settings.OLLAMA_MODEL.strip().lower()
    installed = list_models()
    log.info("Installed Ollama models: %s", installed)

    if configured != "auto":
        if configured in installed:
            log.info("Using configured model: %s", configured)
            return configured
        # Try to pull the explicitly configured model
        if progress_cb:
            progress_cb(f"Downloading model: {configured}…")
        if pull_model(configured, progress_cb):
            return configured
        log.error("Could not install configured model: %s", configured)
        return None

    # Auto mode: find best already-installed model
    for preferred in settings.OLLAMA_PREFERRED_MODELS:
        for inst in installed:
            if preferred in inst:
                log.info("Auto-selected installed model: %s", inst)
                return inst

    # None installed — pull in preferred order
    for preferred in settings.OLLAMA_PREFERRED_MODELS:
        if progress_cb:
            progress_cb(f"No model found. Downloading {preferred}…")
        if pull_model(preferred, progress_cb):
            return preferred

    return None


# ------------------------------------------------------------------ #
#  Text generation
# ------------------------------------------------------------------ #

def generate_response(
    prompt: str,
    model: str,
    system: str = "",
    context: list | None = None,
    stream: bool = False,
) -> str | Generator[str, None, None]:
    """
    Call Ollama /api/generate.
    Returns full string (stream=False) or a generator of chunks.
    """
    payload: dict = {
        "model": model,
        "prompt": prompt,
        "stream": stream,
    }
    if system:
        payload["system"] = system
    if context:
        payload["context"] = context

    if not stream:
        try:
            r = requests.post(
                f"{_BASE}/api/generate",
                json=payload,
                timeout=120,
            )
            r.raise_for_status()
            data = r.json()
            return data.get("response", "")
        except Exception as exc:
            raise RuntimeError(f"Ollama generate error: {exc}") from exc
    else:
        return _stream_generate(payload)


def _stream_generate(payload: dict) -> Generator[str, None, None]:
    try:
        with requests.post(
            f"{_BASE}/api/generate",
            json=payload,
            stream=True,
            timeout=120,
        ) as r:
            r.raise_for_status()
            for line in r.iter_lines():
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                    chunk = obj.get("response", "")
                    if chunk:
                        yield chunk
                    if obj.get("done"):
                        break
                except json.JSONDecodeError:
                    pass
    except Exception as exc:
        raise RuntimeError(f"Ollama stream error: {exc}") from exc
