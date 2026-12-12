#!/usr/bin/env python3
"""Writes the desktop entries of the Debian package, translated into every po/*.po.

Run by debian/rules when the package is built. Usage: tools/menu-entry.py FOLDER
Writes FOLDER/grinrip-config.desktop (applications menu) and
FOLDER/grinrip-rip.desktop ("Rip with grinrip", for video DVDs).
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from grinrip.system.autorun import RIP_ENTRY_ID  # noqa: E402
from grinrip.system.desktop import menu_entry_text, rip_entry_text  # noqa: E402

if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "grinrip-config.desktop").write_text(menu_entry_text(ROOT / "po"), encoding="utf-8")
    (folder / RIP_ENTRY_ID).write_text(rip_entry_text(ROOT / "po"), encoding="utf-8")
