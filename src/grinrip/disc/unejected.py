"""Memory of a DVD ripped but not ejected: it is not ripped again while it stays in the drive.

When the ejection fails, `eject` has often unmounted the DVD already, and the
desktop mounts it again right away: the user service would start grinrip on
it again (watcher.py), which would rip the same film a second time. The memory
is forgotten when the disc leaves the drive (the watcher calls
forget_unejected), and after UNEJECTED_WINDOW_SECONDS in any case.
"""

import json
import time
from pathlib import Path

UNEJECTED_WINDOW_SECONDS = 600


def unejected_file(log_dir: Path) -> Path:
    return log_dir / "unejected.json"


def remember_unejected(log_dir: Path, disc_name: str, now: float | None = None) -> None:
    """Record that this DVD has just been ripped and could not be ejected."""
    stamp = time.time() if now is None else now
    unejected_file(log_dir).write_text(json.dumps({"disc": disc_name, "time": stamp}), encoding="utf-8")


def ripped_and_unejected(log_dir: Path, disc_name: str, now: float | None = None) -> bool:
    """True if this DVD was ripped, then not ejected, less than UNEJECTED_WINDOW_SECONDS ago."""
    try:
        memory = json.loads(unejected_file(log_dir).read_text(encoding="utf-8"))
        age = (time.time() if now is None else now) - float(memory["time"])
        return memory["disc"] == disc_name and 0 <= age < UNEJECTED_WINDOW_SECONDS
    except (OSError, ValueError, KeyError, TypeError):
        return False


def forget_unejected(log_dir: Path) -> None:
    """The disc left the drive (or was ejected): a DVD inserted again is ripped again."""
    unejected_file(log_dir).unlink(missing_ok=True)
