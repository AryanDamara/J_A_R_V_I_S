"""
Command dispatcher — routes cleaned text to the right handler.

Improvements over v1:
- Abstract interface (ICommandDispatcher) for testability
- Dataclass-based Command registry
- Fuzzy matching via difflib
- Command history tracking
- Plugin-ready architecture
- Input validation
- Full type hints
"""

from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from difflib import SequenceMatcher
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple

from commands.browser import open_youtube, open_google
from commands.system import volume_up, volume_down
from commands.timers import tell_time
from utils.speaker import Speaker

logger = logging.getLogger("jarvis.dispatcher")


# ════════════════════════════════════════════════════════
# DATA TYPES
# ════════════════════════════════════════════════════════

class CommandCategory(Enum):
    SYSTEM = "system"
    BROWSER = "browser"
    TIMER = "timer"
    CUSTOM = "custom"


@dataclass
class CommandResult:
    """Outcome of a single command execution."""
    success: bool
    message: str
    command_name: str
    execution_ms: float
    error: Optional[str] = None


@dataclass
class Command:
    """
    Command definition.

    Attributes:
        name:        Unique identifier.
        triggers:    Phrases that activate this command.
        handler:     Callable that returns a spoken-feedback string.
        category:    Grouping for display/logging.
        description: Human-readable label.
        aliases:     Additional trigger phrases.
    """
    name: str
    triggers: List[str]
    handler: Callable[[], str]
    category: CommandCategory = CommandCategory.CUSTOM
    description: str = ""
    aliases: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("Command.name cannot be empty")
        if not self.triggers:
            raise ValueError(f"Command '{self.name}' needs at least one trigger")


# ════════════════════════════════════════════════════════
# ABSTRACT INTERFACE
# ════════════════════════════════════════════════════════

class ICommandDispatcher(ABC):
    @abstractmethod
    def register(self, command: Command) -> None: ...

    @abstractmethod
    def dispatch(self, text: str) -> bool: ...

    @abstractmethod
    def available_commands(self) -> List[Command]: ...


# ════════════════════════════════════════════════════════
# DEFAULT COMMAND REGISTRY
# ════════════════════════════════════════════════════════

DEFAULT_COMMANDS: List[Command] = [
    Command(
        name="open_youtube",
        triggers=["open youtube", "youtube"],
        handler=open_youtube,
        category=CommandCategory.BROWSER,
        description="Open YouTube",
    ),
    Command(
        name="open_google",
        triggers=["open google", "google", "search"],
        handler=open_google,
        category=CommandCategory.BROWSER,
        description="Open Google",
    ),
    Command(
        name="volume_up",
        triggers=["volume up", "louder", "turn it up"],
        handler=volume_up,
        category=CommandCategory.SYSTEM,
        description="Volume up",
    ),
    Command(
        name="volume_down",
        triggers=["volume down", "quieter", "softer"],
        handler=volume_down,
        category=CommandCategory.SYSTEM,
        description="Volume down",
    ),
    Command(
        name="tell_time",
        triggers=["what time", "tell me the time", "current time"],
        handler=tell_time,
        category=CommandCategory.TIMER,
        description="Tell the time",
    ),
]


# ════════════════════════════════════════════════════════
# DISPATCHER IMPLEMENTATION
# ════════════════════════════════════════════════════════

class CommandDispatcher(ICommandDispatcher):
    """
    Matches user input against known commands using fuzzy + substring matching,
    executes the best match, and keeps a bounded history.
    """

    SIMILARITY_THRESHOLD: float = 0.55

    def __init__(
        self,
        config: Dict[str, Any],
        speaker: Optional[Speaker] = None,
        *,
        max_history: int = 500,
    ) -> None:
        self._config = config
        self._speaker = speaker
        self._commands: Dict[str, Command] = {}
        self._history: List[CommandResult] = []
        self._max_history = max_history

        # Auto-register defaults
        for cmd in DEFAULT_COMMANDS:
            self.register(cmd)

        logger.info(f"Dispatcher ready — {len(self._commands)} commands registered.")

    # ── registration ──────────────────────────────────

    def register(self, command: Command) -> None:
        if command.name in self._commands:
            logger.warning(f"Overwriting existing command '{command.name}'")
        self._commands[command.name] = command

    # ── dispatch ──────────────────────────────────────

    def dispatch(self, text: str) -> bool:
        """
        Match *text* → best command → execute → speak result.
        Returns True if a command matched.
        """
        if not text or not isinstance(text, str):
            return False

        text_lower = text.strip().lower()
        match = self._find_best_match(text_lower)

        if match is None:
            return False

        command, score = match
        logger.info(
            f"✅ Matched '{command.description}' (score={score:.2f})"
        )

        result = self._execute(command)
        self._record(result)

        if result.message and self._speaker:
            self._speaker.say(result.message)

        return True

    # ── matching ──────────────────────────────────────

    def _find_best_match(self, text: str) -> Optional[Tuple[Command, float]]:
        best_score: float = 0.0
        best_cmd: Optional[Command] = None

        for cmd in self._commands.values():
            for trigger in cmd.triggers + cmd.aliases:
                tl = trigger.lower()
                # Substring match gets a high guaranteed score
                if tl in text:
                    score = 0.95
                else:
                    score = SequenceMatcher(None, text, tl).ratio()

                if score > best_score:
                    best_score = score
                    best_cmd = cmd

        if best_cmd and best_score >= self.SIMILARITY_THRESHOLD:
            return best_cmd, best_score
        return None

    # ── execution ─────────────────────────────────────

    def _execute(self, command: Command) -> CommandResult:
        t0 = time.time()
        try:
            msg = command.handler()
            return CommandResult(
                success=True,
                message=msg if isinstance(msg, str) else "",
                command_name=command.name,
                execution_ms=(time.time() - t0) * 1000,
            )
        except Exception as exc:
            logger.error(
                f"Command '{command.description}' failed: {exc}",
                exc_info=True,
            )
            return CommandResult(
                success=False,
                message="Sorry, that command failed.",
                command_name=command.name,
                execution_ms=(time.time() - t0) * 1000,
                error=str(exc),
            )

    # ── history ───────────────────────────────────────

    def _record(self, result: CommandResult) -> None:
        self._history.append(result)
        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history:]

    def get_history(self, limit: int = 50) -> List[CommandResult]:
        return self._history[-limit:]

    # ── public queries ────────────────────────────────

    def available_commands(self) -> List[Command]:
        return list(self._commands.values())
