"""Accès à l'éditeur de configuration : entrée du menu des applications et lancement détaché.

L'entrée de menu et l'icône sont installées dans le dossier personnel
(~/.local/share), sans droits d'administrateur ; le menu Xfce les voit aussitôt.
"""

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from grinrip.config.settings import default_config_path
from grinrip.ui.dialogs import ICON_PATH

ENTRY_POINT = Path(__file__).resolve().parents[2] / "grinrip.py"
DESKTOP_FILE_NAME = "grinrip-config.desktop"
ICON_NAME = "grinrip"


def editor_command(config_path: Path) -> list[str]:
    """Commande qui ouvre l'éditeur de configuration ; --config seulement s'il diffère du fichier habituel."""
    option = [] if config_path == default_config_path() else ["--config", str(config_path)]
    return [sys.executable, str(ENTRY_POINT), *option, "config"]


def desktop_entry_text(config_path: Path) -> str:
    """Contenu du fichier .desktop de l'entrée « Grinrip – Configuration »."""
    command = " ".join(_desktop_quote(arg) for arg in editor_command(config_path))
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Grinrip – Configuration\n"
        "Comment=Régler le rip automatique des DVD\n"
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
    """Installe (ou met à jour) l'entrée de menu et l'icône ; renvoie le chemin du fichier .desktop."""
    home = home or Path.home()
    icon = icon_file(home)
    icon.parent.mkdir(parents=True, exist_ok=True)
    icon.write_bytes(ICON_PATH.read_bytes())
    entry = applications_dir(home) / DESKTOP_FILE_NAME
    entry.parent.mkdir(parents=True, exist_ok=True)
    entry.write_text(desktop_entry_text(config_path), encoding="utf-8")
    return entry


def remove_menu_entry(home: Path | None = None) -> bool:
    """Retire l'entrée de menu et l'icône ; renvoie False s'il n'y avait rien à retirer."""
    home = home or Path.home()
    removed = False
    for path in (applications_dir(home) / DESKTOP_FILE_NAME, icon_file(home)):
        if path.exists():
            path.unlink()
            removed = True
    return removed


def start_detached(command: list[str]) -> subprocess.Popen:
    """Lance un programme qui survit à grinrip (nouvelle session, sorties ignorées)."""
    return subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, start_new_session=True)


def open_config_editor(config_path: Path, start: Callable[[list[str]], object] | None = None) -> None:
    """Ouvre l'éditeur dans un processus à part : grinrip peut se terminer sans le fermer."""
    (start or start_detached)(editor_command(config_path))


def _desktop_quote(arg: str) -> str:
    """Argument de la ligne Exec : guillemets si besoin, « % » doublé (spécification freedesktop)."""
    arg = arg.replace("%", "%%")
    if not any(char in arg for char in ' \t"\'\\><~|&;$*?#()`'):
        return arg
    return '"' + "".join("\\" + char if char in '"`$\\' else char for char in arg) + '"'
