"""
jarvis/config/settings.py
Centralised settings loaded once at startup from environment variables.
"""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

# Locate the project root (two levels up from this file)
BASE_DIR = Path(__file__).resolve().parents[2]

# Load .env file if it exists
load_dotenv(BASE_DIR / ".env")


def _get(key: str, default: str = "") -> str:
    return os.environ.get(key, default)


def _get_int(key: str, default: int = 0) -> int:
    try:
        return int(os.environ.get(key, default))
    except (TypeError, ValueError):
        return default


def _get_float(key: str, default: float = 1.0) -> float:
    try:
        return float(os.environ.get(key, default))
    except (TypeError, ValueError):
        return default


# ------------------------------------------------------------------ #
#  Ollama (local LLM)
# ------------------------------------------------------------------ #
OLLAMA_HOST: str = _get("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL: str = _get("OLLAMA_MODEL", "auto")

# Preferred model resolution order when OLLAMA_MODEL=auto
OLLAMA_PREFERRED_MODELS: list[str] = ["deepseek-r1", "mistral", "llama3"]

# ------------------------------------------------------------------ #
#  Remote API
# ------------------------------------------------------------------ #
API_HOST: str = _get("API_HOST", "0.0.0.0")
API_PORT: int = _get_int("API_PORT", 8000)
API_SECRET_TOKEN: str = _get("API_SECRET_TOKEN", "changeme")

# ------------------------------------------------------------------ #
#  Telegram
# ------------------------------------------------------------------ #
TELEGRAM_BOT_TOKEN: str = _get("TELEGRAM_BOT_TOKEN")
TELEGRAM_ALLOWED_USERS: list[int] = [
    int(uid.strip())
    for uid in _get("TELEGRAM_ALLOWED_USERS", "").split(",")
    if uid.strip().isdigit()
]

# Telegram User API (Telethon — личный аккаунт)
TELEGRAM_API_ID: int = _get_int("TELEGRAM_API_ID", 0)
TELEGRAM_API_HASH: str = _get("TELEGRAM_API_HASH", "")
TELEGRAM_PHONE: str = _get("TELEGRAM_PHONE", "")

# ------------------------------------------------------------------ #
#  Smart TV
# ------------------------------------------------------------------ #
TV_IP: str = _get("TV_IP", "192.168.1.100")
TV_PORT: int = _get_int("TV_PORT", 8001)

# ------------------------------------------------------------------ #
#  ADB / Phone
# ------------------------------------------------------------------ #
ADB_DEVICE_SERIAL: str = _get("ADB_DEVICE_SERIAL", "")

# ------------------------------------------------------------------ #
#  Voice
# ------------------------------------------------------------------ #
WAKE_WORD: str = _get("WAKE_WORD", "jarvis")
SPEECH_LANGUAGE: str = _get("SPEECH_LANGUAGE", "en-US")
TTS_RATE: int = _get_int("TTS_RATE", 180)
TTS_VOLUME: float = _get_float("TTS_VOLUME", 1.0)

# ------------------------------------------------------------------ #
#  Logging
# ------------------------------------------------------------------ #
LOG_LEVEL: str = _get("LOG_LEVEL", "INFO")
LOG_FILE: Path = BASE_DIR / _get("LOG_FILE", "logs/jarvis.log")

# Ensure log directory exists
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

# ------------------------------------------------------------------ #
#  Application
# ------------------------------------------------------------------ #
APP_NAME: str = "Jarvis"
APP_VERSION: str = "2.0.0"
ASSETS_DIR: Path = BASE_DIR / "jarvis" / "assets"
