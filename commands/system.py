"""
System commands — volume control via osascript.

Improvements over v1:
- Better error messages with context
- Full type hints
"""

from __future__ import annotations

import logging
import subprocess
from typing import Optional

logger = logging.getLogger("jarvis.commands.system")


def _applescript(script: str) -> str:
    """Run an AppleScript snippet and return stdout."""
    try:
        r = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if r.returncode != 0:
            logger.error(
                f"AppleScript error — cmd: {script[:60]}… | "
                f"stderr: {r.stderr.strip()} | exit: {r.returncode}"
            )
        return r.stdout.strip()
    except subprocess.TimeoutExpired:
        logger.error(f"AppleScript timed out: {script[:60]}…")
        return ""
    except Exception as exc:
        logger.error(f"AppleScript failed: {exc}")
        return ""


def volume_up() -> str:
    """Increase system volume by ~15 %."""
    _applescript(
        "set volume output volume "
        "((output volume of (get volume settings)) + 15)"
    )
    current = _applescript("output volume of (get volume settings)")
    logger.info(f"Volume → {current}%")
    return f"Volume set to {current} percent."


def volume_down() -> str:
    """Decrease system volume by ~15 %."""
    _applescript(
        "set volume output volume "
        "((output volume of (get volume settings)) - 15)"
    )
    current = _applescript("output volume of (get volume settings)")
    logger.info(f"Volume → {current}%")
    return f"Volume set to {current} percent."
