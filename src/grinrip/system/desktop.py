"""Desktop entries of the package, and detached launch of the configuration editor.

Two entries, files of the Debian package (/usr/share/applications) written
when it is built (tools/menu-entry.py), with their names in every language of
po/ and the icon of the windows:
- "Grinrip – Configuration", in the applications menu;
- "Rip with grinrip", not in the menu: an application for video DVDs, offered
  in the window that Nemo or Caja show when one is inserted (system/autorun.py).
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
RIP_ENTRY_NAME = N_("Rip with grinrip")
RIP_ENTRY_COMMENT = N_("Rip the video DVD into a film file")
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
    return _entry_text(po_dir, MENU_ENTRY_NAME, MENU_ENTRY_COMMENT,
                       ["Exec=grinrip config", "Categories=AudioVideo;Video;", "StartupNotify=true"])


def rip_entry_text(po_dir: Path) -> str:
    """Content of the .desktop file of the "Rip with grinrip" entry: the desktop gives it the mount point."""
    return _entry_text(po_dir, RIP_ENTRY_NAME, RIP_ENTRY_COMMENT,
                       ["Exec=grinrip rip --from-desktop %f", "MimeType=x-content/video-dvd;", "NoDisplay=true"])


def _entry_text(po_dir: Path, name: str, comment: str, specific: list[str]) -> str:
    lines = ["[Desktop Entry]", "Type=Application"]
    for key, message in (("Name", name), ("Comment", comment)):
        lines.append(f"{key}={message}")
        for language, translations in _translations(po_dir):
            lines.append(f"{key}[{language}]={translations.gettext(message)}")
    lines += [f"Icon={ICON_NAME}", "Terminal=false", *specific]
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
