"""
J.A.R.V.I.S. custom exceptions and logging utilities.

Provides:
- Custom exception hierarchy for typed error handling
- Rotating log setup (file + console)
- Utility helpers (safe_execute, EventEmitter, RateLimiter)
"""

from __future__ import annotations

import logging
import sys
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, TypeVar

T = TypeVar("T")


# ════════════════════════════════════════════════════════
# EXCEPTION HIERARCHY
# ════════════════════════════════════════════════════════

class JARVISError(Exception):
    """Base exception for all JARVIS errors."""

    def __init__(self, message: str, context: Optional[Dict[str, Any]] = None) -> None:
        self.message = message
        self.context = context or {}
        super().__init__(self.message)

    def __str__(self) -> str:
        if self.context:
            return f"{self.message} (context: {self.context})"
        return self.message


class ConfigurationError(JARVISError):
    """Raised when configuration is invalid or missing."""
    pass


class TranscriptionError(JARVISError):
    """Raised when speech-to-text fails after retries."""
    pass


class RecordingError(JARVISError):
    """Raised when audio recording fails."""
    pass


class TTSError(JARVISError):
    """Raised when text-to-speech output fails."""
    pass


class CommandError(JARVISError):
    """Raised when command dispatch or execution fails."""
    pass


class DependencyError(JARVISError):
    """Raised when a required system dependency is missing."""
    pass


# ════════════════════════════════════════════════════════
# LOGGING SETUP
# ════════════════════════════════════════════════════════

def setup_logging(debug: bool = False, log_dir: Optional[Path] = None) -> None:
    """
    Configure rotating file + console logging.

    Args:
        debug: If True, set level to DEBUG everywhere.
        log_dir: Directory for log files (default: <project>/logs).
    """
    if log_dir is None:
        log_dir = Path(__file__).parent.parent / "logs"
    log_dir.mkdir(exist_ok=True)

    root = logging.getLogger()
    root.setLevel(logging.DEBUG if debug else logging.INFO)
    root.handlers.clear()

    detailed_fmt = "%(asctime)s │ %(name)-25s │ %(levelname)-8s │ %(message)s"
    simple_fmt = "%(levelname)-8s │ %(message)s"

    # Rotating file handler — 10 MB, 5 backups
    fh = RotatingFileHandler(
        log_dir / "jarvis.log",
        maxBytes=10 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter(detailed_fmt))
    root.addHandler(fh)

    # Separate error-only log
    eh = RotatingFileHandler(
        log_dir / "jarvis_errors.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    eh.setLevel(logging.ERROR)
    eh.setFormatter(logging.Formatter(detailed_fmt))
    root.addHandler(eh)

    # Console handler
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.DEBUG if debug else logging.INFO)
    ch.setFormatter(logging.Formatter(simple_fmt))
    root.addHandler(ch)


# ════════════════════════════════════════════════════════
# UTILITY HELPERS
# ════════════════════════════════════════════════════════

def safe_execute(
    func: Callable[..., T],
    *args: Any,
    fallback: Optional[T] = None,
    logger: Optional[logging.Logger] = None,
    **kwargs: Any,
) -> Optional[T]:
    """Run *func* and return its result; on error return *fallback*."""
    try:
        return func(*args, **kwargs)
    except Exception as exc:
        if logger:
            logger.error(f"Error executing {func.__name__}: {exc}", exc_info=True)
        return fallback


class EventEmitter:
    """Lightweight pub/sub for decoupled components."""

    def __init__(self) -> None:
        self._listeners: Dict[str, List[Callable]] = {}

    def on(self, event: str, callback: Callable) -> None:
        self._listeners.setdefault(event, []).append(callback)

    def off(self, event: str, callback: Callable) -> None:
        if event in self._listeners:
            self._listeners[event] = [
                cb for cb in self._listeners[event] if cb is not callback
            ]

    def emit(self, event: str, *args: Any, **kwargs: Any) -> None:
        for cb in self._listeners.get(event, []):
            try:
                cb(*args, **kwargs)
            except Exception as exc:
                logging.getLogger("jarvis.events").error(
                    f"Listener error on '{event}': {exc}"
                )

    def listener_count(self, event: str) -> int:
        return len(self._listeners.get(event, []))


class RateLimiter:
    """Token-bucket-style rate limiter."""

    def __init__(self, max_calls: int = 100, window_seconds: int = 60) -> None:
        self.max_calls = max_calls
        self.window = window_seconds
        self._calls: Dict[str, List[float]] = {}

    def allow(self, action_id: str) -> bool:
        now = time.time()
        history = self._calls.setdefault(action_id, [])
        # Prune expired entries
        self._calls[action_id] = [t for t in history if now - t < self.window]
        if len(self._calls[action_id]) < self.max_calls:
            self._calls[action_id].append(now)
            return True
        return False
