"""
Configure the alpha package logger for colored terminal output.
"""

import sys
from typing import TYPE_CHECKING

from loguru import logger as _base_logger

if TYPE_CHECKING:
    from loguru import Logger, Record


def _alpha_filter(record: "Record") -> bool:
    """Only accept log records emitted by the alpha package logger."""
    return bool(record["extra"].get("source") == "alpha")


# Remove previously registered alpha handler on reload without affecting other sinks
_previous_handler_id: object = globals().get("_handler_id")
if isinstance(_previous_handler_id, int):
    try:
        _base_logger.remove(_previous_handler_id)
    except ValueError:
        pass


# Bind alpha source to isolate alpha terminal output from global sinks
logger: "Logger" = _base_logger.bind(source="alpha")


# Add terminal output when stdout is available
fmt: str = "<green>{time:YYYY-MM-DD HH:mm:ss}</green> <level>{message}</level>"
_handler_id: int | None = None
if sys.stdout is not None:
    _handler_id = _base_logger.add(
        sys.stdout,
        colorize=True,
        format=fmt,
        filter=_alpha_filter,
    )
