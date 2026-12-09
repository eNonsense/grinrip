"""Access to the configuration editor: applications menu entry and detached launch.

The menu entry is a file of the Debian package (/usr/share/applications),
written when the package is built (tools/menu-entry.py), with its name in every
language of po/; its icon is the one of the windows.
"""

import gettext
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from grinrip.config.settings import default_config_path
from grinrip.i18n import N_, load_translations

ENTRY_POINT = Path(__file__).resolve().parents[2] / "grinrip.py"
MENU_ENTRY_NAME = N_("Grinrip – Configuration")
MENU_ENTRY_COMMENT = N_("Set up the automatic ripping of DVDs")
ICON_NAME = "grinrip"


def grinrip_command(config_path: Path, *arguments: str) -> list[str]:
    """Command that runs grinrip with these arguments; --config only if it differs from the usual file."""
    option = [] if config_path == default_config_path() else ["--config", str(config_path)]
    return [sys.executable, str(ENTRY_POINT), *option, *arguments]


def editor_command(config_path: Path) -> list[str]:
    """Command that opens the configuration editor."""
    return grinrip_command(config_path, "config")


def menu_entry_text(po_dir: Path) -> str:
    """Content of the .desktop file of the "Grinrip – Configuration" entry, translated into each po/*.po."""
    lines = ["[Desktop Entry]", "Type=Application"]
    for key, message in (("Name", MENU_ENTRY_NAME), ("Comment", MENU_ENTRY_COMMENT)):
        lines.append(f"{key}={message}")
        for language, translations in _translations(po_dir):
            lines.append(f"{key}[{language}]={translations.gettext(message)}")
    lines += ["Exec=grinrip config", f"Icon={ICON_NAME}", "Terminal=false", "Categories=Settings;",
              "StartupNotify=true"]
    return "\n".join(lines) + "\n"


def _translations(po_dir: Path) -> list[tuple[str, gettext.NullTranslations]]:
    return [(po.stem, load_translations([po.stem], po_dir)) for po in sorted(po_dir.glob("*.po"))]


def start_detached(command: list[str]) -> subprocess.Popen:
    """Start a program that outlives grinrip (new session, outputs ignored)."""
    return subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, start_new_session=True)


def open_config_editor(config_path: Path, start: Callable[[list[str]], object] | None = None) -> None:
    """Open the editor in a separate process: grinrip can exit without closing it."""
    (start or start_detached)(editor_command(config_path))
