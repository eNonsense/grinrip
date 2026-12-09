"""Restore of the thunar-volman settings changed by former installations (setup --undo).

Until step 24, setup made thunar-volman start grinrip on insertion of a video
DVD, after saving the original values. The user service now does it: only the
restore of these values remains, until the Debian package (step 27).
"""

import json
from pathlib import Path

from grinrip.system.xfconf import Xfconf


def default_backup_path() -> Path:
    return Path.home() / ".local" / "state" / "grinrip" / "xfconf-backup.json"


def restore(xfconf: Xfconf, backup_path: Path) -> bool:
    """Restore the saved values; return False if there is no backup."""
    if not backup_path.exists():
        return False
    for saved in json.loads(backup_path.read_text(encoding="utf-8")):
        if saved["value"] is None:
            xfconf.reset(saved["channel"], saved["prop"])
        else:
            xfconf.set(saved["channel"], saved["prop"], saved["value_type"], saved["value"])
    backup_path.unlink()
    return True
