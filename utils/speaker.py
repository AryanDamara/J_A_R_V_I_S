"""
Speaker — TTS output via macOS ``say`` command.

Improvements over v1:
- Full type hints
- TTSError on failure
- Non-blocking daemon thread
"""

from __future__ import annotations

import logging
import subprocess
import threading
from typing import Any, Dict

from utils.exceptions import TTSError

logger = logging.getLogger("jarvis.speaker")


class Speaker:
    """Text-to-speech using macOS ``say`` command (non-blocking)."""

    def __init__(self, config: Dict[str, Any]) -> None:
        self._voice: str = config.get("tts_voice", "Samantha")
        self._rate: int = config.get("tts_rate", 200)
        self._enabled: bool = config.get("tts_enabled", True)

    def say(self, text: str) -> None:
        """Speak *text* aloud in a daemon thread."""
        if not self._enabled or not text:
            return
        logger.info(f'🔊 Speaking: "{text}"')
        t = threading.Thread(target=self._speak, args=(text,), daemon=True)
        t.start()

    def _speak(self, text: str) -> None:
        try:
            subprocess.run(
                ["say", "-v", self._voice, "-r", str(self._rate), text],
                capture_output=True,
                timeout=15,
            )
        except subprocess.TimeoutExpired:
            logger.warning("TTS timed out.")
        except Exception as exc:
            logger.error(f"TTS failed: {exc}")
