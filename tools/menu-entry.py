#!/usr/bin/env python3
"""Writes the menu entry of the Debian package, translated into every po/*.po.

Run by debian/rules when the package is built. Usage: tools/menu-entry.py OUTPUT
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from grinrip.system.desktop import menu_entry_text  # noqa: E402

if __name__ == "__main__":
    Path(sys.argv[1]).write_text(menu_entry_text(ROOT / "po"), encoding="utf-8")
