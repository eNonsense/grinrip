"""Access to the configuration editor: applications menu entry and detached launch.

The menu entry and the icon are installed in the home folder (~/.local/share),
without administrator rights; the Xfce menu sees them immediately.
"""

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from grinrip.config.settings import default_config_path
from grinrip.i18n import _
from grinrip.ui.title_bar import ICON_PATH

ENTRY_POINT = Path(__file__).resolve().parents[2] / "grinrip.py"
DESKTOP_FILE_NAME = "grinrip-config.desktop"
ICON_NAME = "grinrip"


def grinrip_command(config_path: Path, *arguments: str) -> list[str]:
    """Command that runs grinrip with these arguments; --config only if it differs from the usual file."""
    option = [] if config_path == default_config_path() else ["--config", str(config_path)]
    return [sys.executable, str(ENTRY_POINT), *option, *arguments]


def editor_command(config_path: Path) -> list[str]:
    """Command that opens the configuration editor."""
    return grinrip_command(config_path, "config")


def desktop_entry_text(config_path: Path) -> str:
    """Content of the .desktop file of the "Grinrip – Configuration" entry."""
    command = " ".join(_desktop_quote(arg) for arg in editor_command(config_path))
    name = _("Grinrip – Configuration")
    comment = _("Set up the automatic ripping of DVDs")
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={name}\n"
        f"Comment={comment}\n"
        f"Exec={command}\n"
        f"Icon={ICON_NAME}\n"
        "Terminal=false\n"
        "Categories=Settings;\n"
        "StartupNotify=true\n"
    )


def applications_dir(home: Path) -> Path:
    return home / ".local" / "share" / "applications"


def icon_file(home: Path) -> Path:
    return home / ".local" / "share" / "icons" / "hicolor" / "scalable" / "apps" / f"{ICON_NAME}.svg"


def install_menu_entry(config_path: Path, home: Path | None = None) -> Path:
    """Install (or update) the menu entry and the icon; return the path of the .desktop file."""
    home = home or Path.home()
    icon = icon_file(home)
    icon.parent.mkdir(parents=True, exist_ok=True)
    icon.write_bytes(ICON_PATH.read_bytes())
    entry = applications_dir(home) / DESKTOP_FILE_NAME
    entry.parent.mkdir(parents=True, exist_ok=True)
    entry.write_text(desktop_entry_text(config_path), encoding="utf-8")
    return entry


def remove_menu_entry(home: Path | None = None) -> bool:
    """Remove the menu entry and the icon; return False if there was nothing to remove."""
    home = home or Path.home()
    removed = False
    for path in (applications_dir(home) / DESKTOP_FILE_NAME, icon_file(home)):
        if path.exists():
            path.unlink()
            removed = True
    return removed


def start_detached(command: list[str]) -> subprocess.Popen:
    """Start a program that outlives grinrip (new session, outputs ignored)."""
    return subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, start_new_session=True)


def open_config_editor(config_path: Path, start: Callable[[list[str]], object] | None = None) -> None:
    """Open the editor in a separate process: grinrip can exit without closing it."""
    (start or start_detached)(editor_command(config_path))


def _desktop_quote(arg: str) -> str:
    """Argument of the Exec line: quotes if needed, "%" doubled (freedesktop specification)."""
    arg = arg.replace("%", "%%")
    if not any(char in arg for char in ' \t"\'\\><~|&;$*?#()`'):
        return arg
    return '"' + "".join("\\" + char if char in '"`$\\' else char for char in arg) + '"'
