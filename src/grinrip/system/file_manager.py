"""Real file manager (FileManager interface of services.py): Thunar.

Thunar rather than xdg-open: depending on the system, xdg-open may hand
folders to another program (disk usage analyzer…). Thunar also opens sftp://
addresses with the SSH key, thanks to GVFS. Step 25 will choose the file
manager of the current desktop.
"""

from collections.abc import Callable

from grinrip.system.desktop import start_detached


class Thunar:
    def __init__(self, start: Callable[[list[str]], object] = start_detached) -> None:
        self._start = start

    def open_folder(self, location: str) -> None:
        self._start(["thunar", location])
