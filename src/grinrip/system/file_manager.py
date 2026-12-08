"""Gestionnaire de fichiers réel (interface FileManager de services.py) : Thunar.

Thunar plutôt que xdg-open : selon le système, xdg-open peut confier les
dossiers à un autre programme (analyseur de disque…). Thunar ouvre aussi les
adresses sftp:// avec la clé SSH, grâce à GVFS. L'étape 25 choisira le
gestionnaire de fichiers du bureau en cours.
"""

from collections.abc import Callable

from grinrip.system.desktop import start_detached


class Thunar:
    def __init__(self, start: Callable[[list[str]], object] = start_detached) -> None:
        self._start = start

    def open_folder(self, location: str) -> None:
        self._start(["thunar", location])
