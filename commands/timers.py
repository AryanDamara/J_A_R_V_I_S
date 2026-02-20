"""
Timer and time-related commands.
"""

import logging
from datetime import datetime

logger = logging.getLogger("jarvis.commands.timers")


def tell_time() -> str:
    """Return the current time as a speakable string."""
    now = datetime.now()
    time_str = now.strftime("%-I:%M %p")
    logger.info(f"Current time: {time_str}")
    return f"It's currently {time_str}."
