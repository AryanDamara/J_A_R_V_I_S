"""
Settings loader with Pydantic validation.

Loads config/settings.yaml → validates with JARVISSettings → returns dict.
Supports environment variable overrides via JARVIS_* prefix.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from pydantic import BaseModel, Field, field_validator

logger = logging.getLogger("jarvis.config")

CONFIG_PATH = Path(__file__).parent / "settings.yaml"

VALID_HOTKEYS = {
    "right_cmd", "left_cmd",
    "right_alt", "left_alt",
    "right_ctrl", "left_ctrl",
    "f5", "f6", "f7", "f8",
}

VALID_WHISPER_MODELS = {"tiny", "base", "small", "medium", "large"}


class JARVISSettings(BaseModel):
    """Validated JARVIS configuration schema."""

    hotkey: str = Field("right_cmd", description="Push-to-talk key")
    sample_rate: int = Field(16000, ge=8000, le=48000)
    whisper_model: str = Field("base", description="Whisper model size")
    tts_enabled: bool = True
    tts_voice: str = Field("Samantha", min_length=1)
    tts_rate: int = Field(200, ge=50, le=400)
    filler_words: List[str] = Field(default_factory=list)
    debug_mode: bool = False
    transcription_retries: int = Field(2, ge=1, le=5)
    command_timeout_seconds: int = Field(30, ge=5, le=300)

    model_config = {"extra": "allow"}

    # ── validators ────────────────────────────────────

    @field_validator("hotkey", mode="before")
    @classmethod
    def validate_hotkey(cls, v: str) -> str:
        v_lower = v.lower()
        if v_lower not in VALID_HOTKEYS:
            raise ValueError(
                f"Invalid hotkey '{v}'. "
                f"Valid: {', '.join(sorted(VALID_HOTKEYS))}"
            )
        return v_lower

    @field_validator("whisper_model", mode="before")
    @classmethod
    def validate_whisper_model(cls, v: str) -> str:
        v_lower = v.lower()
        if v_lower not in VALID_WHISPER_MODELS:
            raise ValueError(
                f"Invalid whisper_model '{v}'. "
                f"Valid: {', '.join(VALID_WHISPER_MODELS)}"
            )
        return v_lower

    @field_validator("filler_words", mode="before")
    @classmethod
    def validate_filler_words(cls, v: Any) -> List[str]:
        if isinstance(v, list):
            return [str(w).lower() for w in v]
        if isinstance(v, str):
            return [v.lower()]
        return []

    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump(exclude_none=True)


# ── public API ─────────────────────────────────────────

def load() -> Dict[str, Any]:
    """
    Load, validate, and return config as a dict.

    Precedence (highest → lowest):
        1. Environment variables  JARVIS_*
        2. config/settings.yaml
        3. Built-in defaults
    """
    raw: Dict[str, Any] = {}

    # File-based config
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r") as fh:
                raw.update(yaml.safe_load(fh) or {})
            logger.info(f"Loaded config from {CONFIG_PATH}")
        except yaml.YAMLError as exc:
            raise ValueError(f"Invalid YAML in {CONFIG_PATH}: {exc}")
    else:
        logger.info("No settings.yaml found — using defaults.")

    # Environment variable overrides
    for key, value in os.environ.items():
        if key.startswith("JARVIS_"):
            config_key = key[7:].lower()
            try:
                raw[config_key] = yaml.safe_load(value)
            except Exception:
                raw[config_key] = value

    # Validate
    try:
        settings = JARVISSettings(**raw)
        logger.info("Configuration validation passed ✅")
        return settings.to_dict()
    except Exception as exc:
        raise ValueError(f"Invalid configuration: {exc}")


def get_default_config() -> Dict[str, Any]:
    """Return default settings (useful in tests)."""
    return JARVISSettings().to_dict()
