"""Memory of the last "No": a refused DVD is not offered again right away.

Some drives "reload" a protected DVD while reading it: the system unmounts it
then mounts it again, and thunar-volman starts grinrip again as for a new disc.
Without this memory, the rip question would come back right after "No".
"""

import json
import time
from pathlib import Path

REFUSAL_WINDOW_SECONDS = 600  # after that, the same DVD inserted again is offered again


def refusal_file(log_dir: Path) -> Path:
    return log_dir / "refused.json"


def remember_refusal(log_dir: Path, disc_name: str, now: float | None = None) -> None:
    """Record that the rip of this DVD has just been refused."""
    stamp = time.time() if now is None else now
    refusal_file(log_dir).write_text(json.dumps({"disc": disc_name, "time": stamp}), encoding="utf-8")


def recently_refused(log_dir: Path, disc_name: str, now: float | None = None) -> bool:
    """True if this DVD was refused less than REFUSAL_WINDOW_SECONDS ago."""
    try:
        refusal = json.loads(refusal_file(log_dir).read_text(encoding="utf-8"))
        age = (time.time() if now is None else now) - float(refusal["time"])
        return refusal["disc"] == disc_name and 0 <= age < REFUSAL_WINDOW_SECONDS
    except (OSError, ValueError, KeyError, TypeError):
        return False
