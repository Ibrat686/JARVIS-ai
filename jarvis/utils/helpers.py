"""
jarvis/utils/helpers.py
General-purpose helper utilities.
"""

from __future__ import annotations

import re
import subprocess
import sys
import time
from typing import Callable, TypeVar

from jarvis.utils.logger import get_logger

log = get_logger(__name__)

T = TypeVar("T")


# ------------------------------------------------------------------ #
#  Text helpers
# ------------------------------------------------------------------ #

def sanitize_command(text: str) -> str:
    """Strip extra whitespace, trailing punctuation and lower-case a command string.
    Google STT often appends a period or comma to recognised text.
    """
    text = text.strip().lower()
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[.!?,;:]+$", "", text).strip()  # remove trailing STT punctuation
    return text


def extract_after(text: str, keyword: str) -> str:
    """Return the substring that follows *keyword* (case-insensitive)."""
    idx = text.lower().find(keyword.lower())
    if idx == -1:
        return ""
    return text[idx + len(keyword):].strip()


# ------------------------------------------------------------------ #
#  Process helpers
# ------------------------------------------------------------------ #

def run_process(args: list[str], timeout: int = 10) -> tuple[int, str, str]:
    """
    Run a subprocess and return (returncode, stdout, stderr).
    Safe wrapper around subprocess.run.
    """
    try:
        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    except FileNotFoundError:
        msg = f"Executable not found: {args[0]}"
        log.error(msg)
        return -1, "", msg
    except subprocess.TimeoutExpired:
        msg = f"Process timed out: {args}"
        log.error(msg)
        return -2, "", msg
    except Exception as exc:
        log.exception("Unexpected error running process %s", args)
        return -3, "", str(exc)


# ------------------------------------------------------------------ #
#  Retry decorator
# ------------------------------------------------------------------ #

def retry(times: int = 3, delay: float = 1.0, exceptions: tuple = (Exception,)):
    """Simple retry decorator."""
    def decorator(fn: Callable[..., T]) -> Callable[..., T]:
        def wrapper(*args, **kwargs) -> T:
            for attempt in range(1, times + 1):
                try:
                    return fn(*args, **kwargs)
                except exceptions as exc:
                    log.warning(
                        "Attempt %d/%d failed for %s: %s",
                        attempt, times, fn.__name__, exc,
                    )
                    if attempt < times:
                        time.sleep(delay)
            raise RuntimeError(f"All {times} attempts failed for {fn.__name__}")
        return wrapper
    return decorator


# ------------------------------------------------------------------ #
#  Platform guard
# ------------------------------------------------------------------ #

def require_windows(feature: str = "This feature") -> None:
    if sys.platform != "win32":
        raise RuntimeError(f"{feature} is only supported on Windows.")
