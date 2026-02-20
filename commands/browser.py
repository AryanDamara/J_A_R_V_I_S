"""
Browser commands — open URLs in the default browser.
"""

import logging
import webbrowser

logger = logging.getLogger("jarvis.commands.browser")


def open_youtube() -> str:
    """Open YouTube in the default browser."""
    webbrowser.open("https://www.youtube.com")
    logger.info("Opened YouTube.")
    return "Opening YouTube."


def open_google() -> str:
    """Open Google in the default browser."""
    webbrowser.open("https://www.google.com")
    logger.info("Opened Google.")
    return "Opening Google."
