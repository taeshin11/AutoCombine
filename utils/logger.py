"""Logging configuration for KidsClip AutoEditor."""

import logging
import sys
from pathlib import Path


def setup_logger(name: str = "kidsclip", log_file: str | None = None) -> logging.Logger:
    """Create and configure a logger instance."""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)
    formatter = logging.Formatter(
        "[%(asctime)s] %(levelname)-8s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    # Console handler (skip if no stdout, e.g. --windowed exe)
    if sys.stdout is not None:
        import io
        try:
            stream = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        except AttributeError:
            stream = sys.stdout
        console = logging.StreamHandler(stream)
        console.setLevel(logging.INFO)
        console.setFormatter(formatter)
        logger.addHandler(console)

    # File handler — always log to file for debugging
    if not log_file:
        log_file = str(Path.home() / ".kidsclip_autoeditor" / "app.log")
    path = Path(log_file)
    path.parent.mkdir(parents=True, exist_ok=True)
    fh = logging.FileHandler(path, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(formatter)
    logger.addHandler(fh)

    return logger
