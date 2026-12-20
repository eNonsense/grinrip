"""Real copy to the network disk (NetworkCopy interface of services.py), over ssh."""

from pathlib import Path

from grinrip.config.settings import TransferSettings
from grinrip.delivery.transfer import CopyProgress, copy_file


class SshCopy:
    def copy(self, settings: TransferSettings, local: Path, on_progress: CopyProgress, log_path: Path) -> None:
        copy_file(settings, local, on_progress, log_path)
