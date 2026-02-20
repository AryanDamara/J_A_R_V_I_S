"""
Audio recorder — captures mic input while the hotkey is held.

Improvements over v1:
- Full type hints
- Context manager support (__enter__/__exit__)
- cleanup() method for graceful shutdown
- Custom RecordingError exceptions
- Better duration validation
"""

from __future__ import annotations

import logging
import tempfile
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import sounddevice as sd
import soundfile as sf

from utils.exceptions import RecordingError

logger = logging.getLogger("jarvis.recorder")

MIN_DURATION_S: float = 0.3


class AudioRecorder:
    """Records audio from the default mic into a WAV file."""

    def __init__(self, config: Dict[str, Any]) -> None:
        self._sample_rate: int = config.get("sample_rate", 16000)
        self._channels: int = 1
        self._buffer: List[np.ndarray] = []
        self._stream: Optional[sd.InputStream] = None
        self._lock = threading.Lock()

    # ── callbacks ─────────────────────────────────────

    def _audio_cb(
        self,
        indata: np.ndarray,
        frames: int,
        time_info: Any,
        status: sd.CallbackFlags,
    ) -> None:
        if status:
            logger.warning(f"Audio stream status: {status}")
        with self._lock:
            self._buffer.append(indata.copy())

    # ── recording lifecycle ───────────────────────────

    def start(self) -> None:
        """Start capturing audio from the default mic."""
        with self._lock:
            self._buffer = []
        try:
            self._stream = sd.InputStream(
                samplerate=self._sample_rate,
                channels=self._channels,
                dtype="float32",
                callback=self._audio_cb,
            )
            self._stream.start()
            logger.debug("Audio recording started.")
        except Exception as exc:
            self._stream = None
            raise RecordingError(f"Failed to start audio stream: {exc}")

    def stop(self) -> Optional[str]:
        """
        Stop recording and save audio to a temp WAV.

        Returns:
            Path to WAV file, or None if nothing usable was captured.
        """
        if self._stream is None:
            return None

        try:
            self._stream.stop()
            self._stream.close()
        except Exception as exc:
            logger.error(f"Error stopping audio stream: {exc}")
        finally:
            self._stream = None

        with self._lock:
            if not self._buffer:
                logger.warning("Audio buffer is empty.")
                return None
            audio = np.concatenate(self._buffer, axis=0)
            self._buffer = []

        duration = len(audio) / self._sample_rate
        if duration < MIN_DURATION_S:
            logger.info(f"Recording too short ({duration:.2f}s), skipping.")
            return None

        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        sf.write(tmp.name, audio, self._sample_rate)
        logger.debug(f"Saved {duration:.1f}s of audio → {tmp.name}")
        return tmp.name

    def cleanup(self) -> None:
        """Release resources on shutdown."""
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None

    # ── context manager ───────────────────────────────

    def __enter__(self) -> AudioRecorder:
        self.start()
        return self

    def __exit__(self, *_: Any) -> None:
        self.stop()
