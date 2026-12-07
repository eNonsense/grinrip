"""Journal de grinrip et protection contre deux rips simultanés.

Lancé par thunar-volman, grinrip n'a pas de terminal : le journal
~/.cache/grinrip/grinrip.log est le seul moyen de comprendre ce qui s'est passé.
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
    """Écrit le journal dans grinrip.log (ajout) et, si demandé, dans le terminal ; renvoie son chemin."""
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
    """Ferme les fichiers du journal (utile en fin de commande et dans les tests)."""
    logger = logging.getLogger("grinrip")
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()


@contextmanager
def single_instance(log_dir: Path) -> Iterator[bool]:
    """Vrai si aucun autre rip n'est en cours ; le verrou est libéré à la sortie, même après un plantage."""
    log_dir.mkdir(parents=True, exist_ok=True)
    with (log_dir / "grinrip.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        yield True
