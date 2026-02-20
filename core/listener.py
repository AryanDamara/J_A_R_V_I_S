"""
Hotkey listener — global push-to-talk using pynput.

Improvements over v1:
- Full type hints
- Validates hotkey at init via ConfigurationError
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, Optional

from pynput import keyboard

from utils.exceptions import ConfigurationError

logger = logging.getLogger("jarvis.listener")

KEY_MAP: Dict[str, keyboard.Key] = {
    "right_cmd": keyboard.Key.cmd_r,
    "left_cmd": keyboard.Key.cmd_l,
    "right_alt": keyboard.Key.alt_r,
    "left_alt": keyboard.Key.alt_l,
    "right_ctrl": keyboard.Key.ctrl_r,
    "left_ctrl": keyboard.Key.ctrl_l,
    "f5": keyboard.Key.f5,
    "f6": keyboard.Key.f6,
    "f7": keyboard.Key.f7,
    "f8": keyboard.Key.f8,
}


class HotkeyListener:
    """Global push-to-talk hotkey listener."""

    def __init__(
        self,
        config: Dict[str, Any],
        on_activate: Callable[[], None],
        on_deactivate: Callable[[], None],
    ) -> None:
        self._hotkey_name: str = config.get("hotkey", "right_cmd")
        if self._hotkey_name not in KEY_MAP:
            raise ConfigurationError(
                f"Unknown hotkey '{self._hotkey_name}'. "
                f"Valid: {', '.join(sorted(KEY_MAP))}"
            )
        self._hotkey: keyboard.Key = KEY_MAP[self._hotkey_name]
        self._on_activate = on_activate
        self._on_deactivate = on_deactivate
        self._is_pressed = False
        self._listener: Optional[keyboard.Listener] = None

    def _on_press(self, key: keyboard.Key) -> None:
        if key == self._hotkey and not self._is_pressed:
            self._is_pressed = True
            try:
                self._on_activate()
            except Exception as exc:
                logger.error(f"on_activate error: {exc}", exc_info=True)

    def _on_release(self, key: keyboard.Key) -> None:
        if key == self._hotkey and self._is_pressed:
            self._is_pressed = False
            try:
                self._on_deactivate()
            except Exception as exc:
                logger.error(f"on_deactivate error: {exc}", exc_info=True)

    def start(self) -> None:
        """Start the listener (blocking)."""
        logger.info(f"Hotkey listener started — key: {self._hotkey_name}")
        with keyboard.Listener(
            on_press=self._on_press,
            on_release=self._on_release,
        ) as self._listener:
            self._listener.join()

    def stop(self) -> None:
        if self._listener:
            self._listener.stop()
            logger.info("Hotkey listener stopped.")
