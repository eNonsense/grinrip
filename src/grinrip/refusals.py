"""Mémoire du dernier « Non » : un DVD refusé n'est pas reproposé aussitôt.

Certains lecteurs « rechargent » un DVD protégé pendant sa lecture : le système
le démonte puis le remonte, et thunar-volman relance grinrip comme pour un
nouveau disque. Sans cette mémoire, la question reviendrait juste après « Non ».
"""

import json
import time
from pathlib import Path

REFUSAL_WINDOW_SECONDS = 600  # au-delà, le même DVD réinséré est de nouveau proposé


def refusal_file(log_dir: Path) -> Path:
    return log_dir / "refused.json"


def remember_refusal(log_dir: Path, disc_name: str, now: float | None = None) -> None:
    """Note que le rip de ce DVD vient d'être refusé."""
    stamp = time.time() if now is None else now
    refusal_file(log_dir).write_text(json.dumps({"disc": disc_name, "time": stamp}), encoding="utf-8")


def recently_refused(log_dir: Path, disc_name: str, now: float | None = None) -> bool:
    """Vrai si ce DVD a été refusé il y a moins de REFUSAL_WINDOW_SECONDS."""
    try:
        refusal = json.loads(refusal_file(log_dir).read_text(encoding="utf-8"))
        age = (time.time() if now is None else now) - float(refusal["time"])
        return refusal["disc"] == disc_name and 0 <= age < REFUSAL_WINDOW_SECONDS
    except (OSError, ValueError, KeyError, TypeError):
        return False
