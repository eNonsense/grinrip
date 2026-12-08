"""Copie réelle vers le disque réseau (interface NetworkCopy de services.py), par ssh."""

from pathlib import Path

from grinrip.config.settings import TransferSettings
from grinrip.delivery.transfer import CopyProgress, check_remote, copy_file


class SshCopy:
    def check(self, settings: TransferSettings) -> None:
        check_remote(settings)

    def copy(self, settings: TransferSettings, local: Path, on_progress: CopyProgress, log_path: Path) -> None:
        copy_file(settings, local, on_progress, log_path)
