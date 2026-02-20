"""
Text cleaner — strips filler words and normalises transcribed text.

Improvements over v1:
- Full type hints
- Configurable via settings.yaml filler_words list
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List

logger = logging.getLogger("jarvis.text_cleaner")

DEFAULT_FILLER_WORDS: List[str] = [
    "um", "uh", "uhh", "umm", "hmm", "hm",
    "like", "you know", "basically", "actually",
    "literally", "right", "so", "well", "okay so",
    "i mean", "sort of", "kind of",
]


class TextCleaner:
    """Regex-based filler-word removal and whitespace normalisation."""

    def __init__(self, config: Dict[str, Any]) -> None:
        custom: List[str] = config.get("filler_words", [])
        fillers = custom if custom else DEFAULT_FILLER_WORDS
        # Longest first so "okay so" matches before "so"
        sorted_fillers = sorted(fillers, key=len, reverse=True)
        escaped = [re.escape(w) for w in sorted_fillers]
        self._pattern = re.compile(
            r"\b(?:" + "|".join(escaped) + r")\b",
            re.IGNORECASE,
        )

    def clean(self, text: str) -> str:
        """Remove fillers, collapse whitespace, fix punctuation."""
        if not text:
            return ""

        cleaned = self._pattern.sub("", text)
        cleaned = re.sub(r"\s{2,}", " ", cleaned)           # collapse spaces
        cleaned = re.sub(r"\s+([.,!?;:])", r"\1", cleaned)  # space before punct
        cleaned = cleaned.strip()
        cleaned = re.sub(r"^[.,;:]+\s*", "", cleaned)       # leading punct

        if cleaned != text.strip():
            logger.debug(f'Cleaned: "{text.strip()}" → "{cleaned}"')

        return cleaned
