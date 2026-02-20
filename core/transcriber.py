"""
Speech-to-text transcriber — wraps OpenAI Whisper for local transcription.

Improvements over v1:
- Singleton pattern — loads the large model exactly once
- Thread-safe via lock
- Retry logic with exponential backoff
- Typed throughout
- Context-manager support
- Proper cleanup of temp audio files
"""

from __future__ import annotations

import logging
import os
import time
import threading
from pathlib import Path
from typing import Any, Dict, Optional

from utils.exceptions import TranscriptionError, DependencyError

try:
    import whisper
except ImportError:
    raise DependencyError(
        "openai-whisper is not installed. "
        "Run: pip install openai-whisper"
    )

logger = logging.getLogger("jarvis.transcriber")


class Transcriber:
    """
    Local STT using OpenAI Whisper.

    Uses the singleton pattern so the heavy model is loaded only once,
    even if multiple Transcriber instances are created.
    """

    _instance: Optional[Transcriber] = None
    _model: Optional[Any] = None
    _lock: threading.Lock = threading.Lock()

    # ── singleton wiring ──────────────────────────────

    def __new__(cls, config: Dict[str, Any]) -> Transcriber:
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    inst = super().__new__(cls)
                    inst._initialized = False
                    cls._instance = inst
        return cls._instance

    def __init__(self, config: Dict[str, Any]) -> None:
        if self._initialized:
            return
        self._config = config
        self._model_name: str = config.get("whisper_model", "base")
        self._sample_rate: int = config.get("sample_rate", 16000)
        self._max_retries: int = config.get("transcription_retries", 2)
        self._load_model()
        self._initialized = True

    # ── model loading ─────────────────────────────────

    def _load_model(self) -> None:
        if Transcriber._model is not None:
            logger.debug("Reusing cached Whisper model.")
            self.model = Transcriber._model
            return

        try:
            logger.info(f"Loading Whisper model '{self._model_name}'…")
            t0 = time.time()
            Transcriber._model = whisper.load_model(self._model_name, device="cpu")
            elapsed = time.time() - t0
            logger.info(f"Whisper model loaded in {elapsed:.1f}s")
            self.model = Transcriber._model
        except RuntimeError as exc:
            raise TranscriptionError(
                f"Failed to load Whisper model '{self._model_name}': {exc}. "
                "Check disk space and available RAM."
            )

    # ── transcription ─────────────────────────────────

    def transcribe(
        self,
        audio_path: str,
        language: str = "en",
    ) -> str:
        """
        Transcribe *audio_path* → text.

        Retries up to ``self._max_retries`` times with backoff.
        Raises TranscriptionError if every attempt fails.
        """
        path = Path(audio_path)
        if not path.exists():
            raise TranscriptionError(f"Audio file not found: {audio_path}")
        if path.stat().st_size == 0:
            raise TranscriptionError(f"Audio file is empty: {audio_path}")

        last_err: Optional[Exception] = None
        for attempt in range(1, self._max_retries + 1):
            try:
                t0 = time.time()
                result = self.model.transcribe(
                    audio_path,
                    language=language,
                    fp16=False,
                    verbose=False,
                )
                elapsed = time.time() - t0
                text = result.get("text", "").strip()
                logger.info(f"Transcription ({elapsed:.1f}s): \"{text}\"")
                self._cleanup(audio_path)
                return text
            except FileNotFoundError:
                self._cleanup(audio_path)
                raise TranscriptionError(f"Audio file disappeared: {audio_path}")
            except Exception as exc:
                last_err = exc
                logger.warning(
                    f"Transcription attempt {attempt}/{self._max_retries} failed: {exc}"
                )
                if attempt < self._max_retries:
                    time.sleep(1 * attempt)  # simple backoff

        self._cleanup(audio_path)
        raise TranscriptionError(
            f"Transcription failed after {self._max_retries} attempts. "
            f"Last error: {last_err}"
        )

    # ── helpers ───────────────────────────────────────

    @staticmethod
    def _cleanup(audio_path: str) -> None:
        try:
            if audio_path and Path(audio_path).exists():
                os.unlink(audio_path)
        except OSError:
            pass

    def __enter__(self) -> Transcriber:
        return self

    def __exit__(self, *_: Any) -> None:
        pass  # model stays cached

    @property
    def is_loaded(self) -> bool:
        return self.model is not None

    @classmethod
    def reset(cls) -> None:
        """Force-unload model (for testing only)."""
        cls._model = None
        cls._instance = None
