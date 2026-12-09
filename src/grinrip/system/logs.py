"""Grinrip log and protection against two simultaneous rips.

Started by the user service, grinrip has no terminal: the log
~/.cache/grinrip/grinrip.log is the only way to understand what happened.
"""

import fcntl
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

LOG_FORMAT = "%(asctime)s %(levelname)-7s %(message)s"


def default_log_dir() -> Path:
    return Path.home() / ".cache" / "grinrip"


def setup_logging(log_dir: Path, console: bool = True) -> Path:
    """Write the log to grinrip.log (append) and, if requested, to the terminal; return its path."""
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "grinrip.log"
    logger = logging.getLogger("grinrip")
    logger.setLevel(logging.INFO)
    for old in logger.handlers[:]:
        logger.removeHandler(old)
        old.close()
    handlers: list[logging.Handler] = [logging.FileHandler(log_file, encoding="utf-8")]
    if console:
        handlers.append(logging.StreamHandler())
    for handler in handlers:
        handler.setFormatter(logging.Formatter(LOG_FORMAT))
        logger.addHandler(handler)
    return log_file


def close_logging() -> None:
    """Close the log files (useful at the end of a command and in the tests)."""
    logger = logging.getLogger("grinrip")
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()


@contextmanager
def single_instance(log_dir: Path) -> Iterator[bool]:
    """True if no other rip is running; the lock is released on exit, even after a crash."""
    log_dir.mkdir(parents=True, exist_ok=True)
    with (log_dir / "grinrip.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        yield True
