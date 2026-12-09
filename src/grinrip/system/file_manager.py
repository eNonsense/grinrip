"""Real file manager (FileManager interface of services.py): the one of the current desktop.

The desktop is read from XDG_CURRENT_DESKTOP ("ubuntu:GNOME", "XFCE"…). If
it is unknown or its file manager is missing, the default application for
folders is used, but only if it is a file manager: on some systems, folders
go to the disk usage analyzer or to a code editor. xdg-open is not used for
that reason. All these file managers open sftp:// addresses (GVFS, or KIO
for Dolphin) with the SSH key.
"""

import os
import shutil
from collections.abc import Callable
from dataclasses import dataclass

from grinrip.system.desktop import start_detached

# Desktop (lower case, as in XDG_CURRENT_DESKTOP) → file managers, the first installed one is used.
DESKTOP_FILE_MANAGERS = {
    "gnome": ("nautilus",),
    "unity": ("nautilus",),
    "x-cinnamon": ("nemo",),
    "cinnamon": ("nemo",),
    "mate": ("caja",),
    "xfce": ("thunar",),
    "kde": ("dolphin",),
    "lxqt": ("pcmanfm-qt",),
    "budgie": ("nemo", "nautilus"),
    "pantheon": ("io.elementary.files",),
    "cosmic": ("cosmic-files",),
}


@dataclass(frozen=True)
class FolderApp:
    """The default application for folders (from its .desktop file)."""

    app_id: str
    executable: str
    categories: str  # "GNOME;GTK;Utility;Core;FileManager;"

    @property
    def is_file_manager(self) -> bool:
        return "FileManager" in self.categories.split(";")


def desktop_file_manager(desktops: str, which: Callable[[str], str | None] = shutil.which) -> str | None:
    """Command of the file manager of the desktop, if it is known and installed."""
    for desktop in desktops.lower().split(":"):
        for command in DESKTOP_FILE_MANAGERS.get(desktop, ()):
            if which(command):
                return command
    return None


def default_folder_app() -> FolderApp | None:
    """Default application for folders, as the desktop has set it (Gio)."""
    from gi.repository import Gio

    app = Gio.AppInfo.get_default_for_type("inode/directory", False)
    if app is None:
        return None
    return FolderApp(app.get_id() or "", app.get_executable() or "", app.get_categories() or "")


class DesktopFileManager:
    def __init__(self, desktops: str | None = None,
                 which: Callable[[str], str | None] = shutil.which,
                 default_app: Callable[[], FolderApp | None] = default_folder_app,
                 start: Callable[[list[str]], object] = start_detached) -> None:
        self._desktops = os.environ.get("XDG_CURRENT_DESKTOP", "") if desktops is None else desktops
        self._which = which
        self._default_app = default_app
        self._start = start

    def command(self) -> str:
        """File manager to use; raises OSError if there is none."""
        command = desktop_file_manager(self._desktops, self._which)
        if command:
            return command
        app = self._default_app()
        if app is None:
            raise OSError(f"no file manager known for the desktop {self._desktops!r}, no default folder application")
        if not app.is_file_manager:
            raise OSError(f"the default folder application ({app.app_id}) is not a file manager")
        return app.executable

    def open_folder(self, location: str) -> None:
        self._start([self.command(), location])
