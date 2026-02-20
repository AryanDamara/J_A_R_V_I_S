"""
J.A.R.V.I.S. Phase 1 — Entry Point

Orchestrates the push-to-talk loop:
  listen → record → transcribe → clean → dispatch

Improvements over v1:
- JARVISOrchestrator class with dependency injection
- Pre-flight dependency & platform checks
- Config validation via Pydantic
- Handles SIGINT, SIGTERM, SIGHUP
- Rotating log setup
"""

from __future__ import annotations

import logging
import platform
import signal
import sys
from typing import Any, Dict, Optional

from core.listener import HotkeyListener
from core.recorder import AudioRecorder
from core.transcriber import Transcriber
from core.dispatcher import CommandDispatcher
from utils.text_cleaner import TextCleaner
from utils.speaker import Speaker
from utils.exceptions import (
    JARVISError,
    ConfigurationError,
    DependencyError,
    setup_logging,
)
from config import settings

logger = logging.getLogger("jarvis")


# ════════════════════════════════════════════════════════
# PRE-FLIGHT CHECKS
# ════════════════════════════════════════════════════════

_REQUIRED_PACKAGES = {
    "whisper":     "openai-whisper",
    "sounddevice": "sounddevice",
    "soundfile":   "soundfile",
    "numpy":       "numpy",
    "pynput":      "pynput",
    "yaml":        "PyYAML",
}


def _check_dependencies() -> None:
    """Import-test every required package and raise if any are missing."""
    missing = []
    for module, pip_name in _REQUIRED_PACKAGES.items():
        try:
            __import__(module)
        except ImportError:
            missing.append(pip_name)
    if missing:
        raise DependencyError(
            "Missing packages — install with:\n"
            f"  pip install {' '.join(missing)}"
        )


def _check_platform() -> None:
    if platform.system() != "Darwin":
        logger.warning(
            f"JARVIS is optimised for macOS. "
            f"Running on {platform.system()} may have limited functionality."
        )


# ════════════════════════════════════════════════════════
# ORCHESTRATOR
# ════════════════════════════════════════════════════════

class JARVISOrchestrator:
    """
    Wires up all Phase-1 modules and runs the main event loop.

    Accepts optional pre-built instances for each component so tests
    can inject mocks (dependency-injection pattern).
    """

    def __init__(
        self,
        config: Dict[str, Any],
        *,
        recorder: Optional[AudioRecorder] = None,
        transcriber: Optional[Transcriber] = None,
        cleaner: Optional[TextCleaner] = None,
        speaker: Optional[Speaker] = None,
        dispatcher: Optional[CommandDispatcher] = None,
    ) -> None:
        self._config = config
        self._recorder = recorder or AudioRecorder(config)
        self._transcriber = transcriber or Transcriber(config)
        self._cleaner = cleaner or TextCleaner(config)
        self._speaker = speaker or Speaker(config)
        self._dispatcher = dispatcher or CommandDispatcher(config, self._speaker)
        self._listener: Optional[HotkeyListener] = None
        self._running = False
        logger.info("JARVISOrchestrator initialised ✅")

    # ── hotkey callbacks ──────────────────────────────

    def _on_activate(self) -> None:
        logger.info("🎙️  Listening…")
        try:
            self._recorder.start()
        except Exception as exc:
            logger.error(f"Recording failed to start: {exc}", exc_info=True)
            self._speaker.say("Recording failed. Please try again.")

    def _on_deactivate(self) -> None:
        try:
            audio_path = self._recorder.stop()
            if audio_path is None:
                logger.warning("No audio captured.")
                return

            logger.info("⏳ Transcribing…")
            raw_text = self._transcriber.transcribe(audio_path)
            if not raw_text:
                logger.warning("Transcription returned empty.")
                self._speaker.say("I didn't catch that. Please try again.")
                return

            clean_text = self._cleaner.clean(raw_text)
            logger.info(f'📝 You said: "{clean_text}"')

            matched = self._dispatcher.dispatch(clean_text)
            if not matched:
                logger.info("🤷 No matching command found.")
        except Exception as exc:
            logger.error(f"Processing error: {exc}", exc_info=True)
            self._speaker.say("An error occurred. Check the logs.")

    # ── lifecycle ─────────────────────────────────────

    def start(self) -> None:
        self._listener = HotkeyListener(
            config=self._config,
            on_activate=self._on_activate,
            on_deactivate=self._on_deactivate,
        )
        self._running = True

        # Register signal handlers
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, self._shutdown)
        if hasattr(signal, "SIGHUP"):
            signal.signal(signal.SIGHUP, self._shutdown)

        hotkey = self._config.get("hotkey", "right_cmd")
        logger.info(f"✅ J.A.R.V.I.S. is ready. Hold [{hotkey}] to speak.")
        logger.info("Press Ctrl+C to exit.")
        self._listener.start()  # blocks

    def _shutdown(self, signum: int, _frame: Any) -> None:
        if not self._running:
            return
        logger.info(f"\n👋 Received signal {signum} — shutting down…")
        self._running = False
        if self._listener:
            self._listener.stop()
        self._recorder.cleanup()
        logger.info("Shutdown complete.")
        sys.exit(0)


# ════════════════════════════════════════════════════════
# MAIN
# ════════════════════════════════════════════════════════

def main() -> None:
    """Entry point."""
    try:
        config = settings.load()
        setup_logging(debug=config.get("debug_mode", False))

        logger.info("=" * 50)
        logger.info("J.A.R.V.I.S. Phase 1 — Starting up")
        logger.info("=" * 50)

        _check_dependencies()
        _check_platform()

        orchestrator = JARVISOrchestrator(config)
        orchestrator.start()

    except (ConfigurationError, DependencyError) as exc:
        print(f"❌ {exc}", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        logging.getLogger("jarvis").error(f"Fatal: {exc}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
