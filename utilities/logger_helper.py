"""File logging for camera instances."""

from __future__ import annotations

import logging
import re
from pathlib import Path

LOG_DIR = Path(r"C:\ProgramData\LAB\hardware\cameras\logs")


def _sanitize(value: str) -> str:
    return re.sub(r"[^\w\-.]", "_", value)


def _resolve_level(level: int | str) -> int:
    if isinstance(level, int):
        return level
    resolved = logging.getLevelName(level.upper())
    if isinstance(resolved, int):
        return resolved
    raise ValueError(
        f"Unknown log level {level!r}; use DEBUG, INFO, WARNING, ERROR, or CRITICAL"
    )


def _apply_level(logger: logging.Logger, level: int) -> None:
    logger.setLevel(level)
    for handler in logger.handlers:
        handler.setLevel(level)


class CameraLogger:
    """One file logger per camera identity; reused if the same camera reconnects."""

    _cache: dict[str, logging.Logger] = {}

    @classmethod
    def get(
        cls,
        camera_id: str,
        name: str,
        serial: str,
        device_name: str | None = None,
        level: int | str = logging.WARNING,
    ) -> logging.Logger:
        parts = [_sanitize(camera_id), _sanitize(name), _sanitize(serial)]
        if device_name:
            parts.append(_sanitize(device_name))
        key = "_".join(parts)
        resolved_level = _resolve_level(level)

        if key in cls._cache:
            logger = cls._cache[key]
            _apply_level(logger, resolved_level)
            return logger

        LOG_DIR.mkdir(parents=True, exist_ok=True)
        logger = logging.getLogger(key)
        logger.propagate = False

        if not logger.handlers:
            handler = logging.FileHandler(LOG_DIR / f"{key}.log")
            handler.setFormatter(
                logging.Formatter("%(asctime)s %(levelname)s %(message)s")
            )
            logger.addHandler(handler)

        _apply_level(logger, resolved_level)
        cls._cache[key] = logger
        return logger
