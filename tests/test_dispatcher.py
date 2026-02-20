"""
Comprehensive test suite for J.A.R.V.I.S. Phase 1.

Covers:
- Text cleaner (filler removal, normalisation)
- Command dispatcher (matching, history, edge cases)
- Config validation (Pydantic schema)
- Exceptions hierarchy
- Utilities (EventEmitter, RateLimiter)
"""

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# Ensure project root is importable
sys.path.insert(0, str(Path(__file__).parent.parent))


# ════════════════════════════════════════════════════════
# TEXT CLEANER
# ════════════════════════════════════════════════════════

class TestTextCleaner:

    def setup_method(self) -> None:
        from utils.text_cleaner import TextCleaner
        self.cleaner = TextCleaner(config={})

    def test_removes_um(self) -> None:
        assert self.cleaner.clean("um open youtube") == "open youtube"

    def test_removes_uh(self) -> None:
        assert self.cleaner.clean("uh open google") == "open google"

    def test_removes_like(self) -> None:
        assert self.cleaner.clean("like volume up") == "volume up"

    def test_removes_multiple_fillers(self) -> None:
        result = self.cleaner.clean("um like uh open youtube")
        assert "um" not in result.lower()
        assert "uh" not in result.lower()
        assert "youtube" in result.lower()

    def test_preserves_real_content(self) -> None:
        assert self.cleaner.clean("open youtube") == "open youtube"

    def test_empty_string(self) -> None:
        assert self.cleaner.clean("") == ""

    def test_collapses_whitespace(self) -> None:
        assert "  " not in self.cleaner.clean("um   open   youtube")

    def test_strips_edges(self) -> None:
        assert self.cleaner.clean("  open youtube  ") == "open youtube"

    def test_case_insensitive(self) -> None:
        result = self.cleaner.clean("UM open youtube")
        assert "um" not in result.lower()
        assert "youtube" in result.lower()

    def test_you_know_phrase(self) -> None:
        result = self.cleaner.clean("you know open google")
        assert "you know" not in result.lower()
        assert "google" in result.lower()


# ════════════════════════════════════════════════════════
# COMMAND DISPATCHER
# ════════════════════════════════════════════════════════

class _MockSpeaker:
    def __init__(self) -> None:
        self.spoken: list[str] = []

    def say(self, text: str) -> None:
        self.spoken.append(text)


class TestCommandDispatcher:

    def setup_method(self) -> None:
        from core.dispatcher import CommandDispatcher
        self.speaker = _MockSpeaker()
        self.dispatcher = CommandDispatcher(config={}, speaker=self.speaker)

    def test_matches_youtube(self) -> None:
        assert self.dispatcher.dispatch("open youtube") is True

    def test_matches_google(self) -> None:
        assert self.dispatcher.dispatch("open google") is True

    def test_matches_volume_up(self) -> None:
        assert self.dispatcher.dispatch("volume up") is True

    def test_matches_volume_down(self) -> None:
        assert self.dispatcher.dispatch("volume down") is True

    def test_matches_time(self) -> None:
        assert self.dispatcher.dispatch("what time is it") is True

    def test_no_match(self) -> None:
        assert self.dispatcher.dispatch("make me a sandwich") is False

    def test_empty_string(self) -> None:
        assert self.dispatcher.dispatch("") is False

    def test_case_insensitive(self) -> None:
        assert self.dispatcher.dispatch("OPEN YOUTUBE") is True

    def test_partial_keyword(self) -> None:
        assert self.dispatcher.dispatch("can you open youtube for me") is True

    def test_speaker_called(self) -> None:
        self.dispatcher.dispatch("what time is it")
        assert len(self.speaker.spoken) > 0

    def test_history_recorded(self) -> None:
        self.dispatcher.dispatch("volume up")
        self.dispatcher.dispatch("open google")
        history = self.dispatcher.get_history()
        assert len(history) == 2
        assert history[0].command_name == "volume_up"
        assert history[1].command_name == "open_google"

    def test_available_commands(self) -> None:
        cmds = self.dispatcher.available_commands()
        names = {c.name for c in cmds}
        assert "open_youtube" in names
        assert "volume_up" in names


# ════════════════════════════════════════════════════════
# CONFIG VALIDATION
# ════════════════════════════════════════════════════════

class TestConfigValidation:

    def test_defaults_valid(self) -> None:
        from config.settings import JARVISSettings
        s = JARVISSettings()
        assert s.hotkey == "right_cmd"
        assert s.whisper_model == "base"
        assert s.sample_rate == 16000

    def test_invalid_hotkey(self) -> None:
        from config.settings import JARVISSettings
        with pytest.raises(ValueError, match="Invalid hotkey"):
            JARVISSettings(hotkey="spacebar")

    def test_invalid_model(self) -> None:
        from config.settings import JARVISSettings
        with pytest.raises(ValueError, match="Invalid whisper_model"):
            JARVISSettings(whisper_model="xlarge")

    def test_sample_rate_too_low(self) -> None:
        from config.settings import JARVISSettings
        with pytest.raises(ValueError):
            JARVISSettings(sample_rate=4000)

    def test_tts_rate_bounds(self) -> None:
        from config.settings import JARVISSettings
        with pytest.raises(ValueError):
            JARVISSettings(tts_rate=500)

    def test_to_dict(self) -> None:
        from config.settings import JARVISSettings
        d = JARVISSettings(hotkey="f5").to_dict()
        assert d["hotkey"] == "f5"
        assert isinstance(d, dict)

    def test_filler_words_normalised(self) -> None:
        from config.settings import JARVISSettings
        s = JARVISSettings(filler_words=["UM", "Uh"])
        assert s.filler_words == ["um", "uh"]


# ════════════════════════════════════════════════════════
# EXCEPTIONS
# ════════════════════════════════════════════════════════

class TestExceptions:

    def test_jarvis_error_str(self) -> None:
        from utils.exceptions import JARVISError
        e = JARVISError("boom", {"key": "val"})
        assert "boom" in str(e)
        assert "key" in str(e)

    def test_config_error_inherits(self) -> None:
        from utils.exceptions import ConfigurationError, JARVISError
        e = ConfigurationError("bad config")
        assert isinstance(e, JARVISError)

    def test_transcription_error(self) -> None:
        from utils.exceptions import TranscriptionError
        e = TranscriptionError("failed")
        assert "failed" in str(e)


# ════════════════════════════════════════════════════════
# UTILITIES
# ════════════════════════════════════════════════════════

class TestEventEmitter:

    def test_emit_receive(self) -> None:
        from utils.exceptions import EventEmitter
        emitter = EventEmitter()
        received: list[str] = []
        emitter.on("test", lambda x: received.append(x))
        emitter.emit("test", "hello")
        assert received == ["hello"]

    def test_multiple_listeners(self) -> None:
        from utils.exceptions import EventEmitter
        emitter = EventEmitter()
        results: list[int] = []
        emitter.on("e", lambda: results.append(1))
        emitter.on("e", lambda: results.append(2))
        emitter.emit("e")
        assert results == [1, 2]

    def test_off(self) -> None:
        from utils.exceptions import EventEmitter
        emitter = EventEmitter()
        results: list[int] = []
        cb = lambda: results.append(1)
        emitter.on("e", cb)
        emitter.off("e", cb)
        emitter.emit("e")
        assert results == []


class TestRateLimiter:

    def test_allows_within_limit(self) -> None:
        from utils.exceptions import RateLimiter
        limiter = RateLimiter(max_calls=3, window_seconds=60)
        assert all(limiter.allow("a") for _ in range(3))

    def test_blocks_over_limit(self) -> None:
        from utils.exceptions import RateLimiter
        limiter = RateLimiter(max_calls=2, window_seconds=60)
        limiter.allow("a")
        limiter.allow("a")
        assert limiter.allow("a") is False
