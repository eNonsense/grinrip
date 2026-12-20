"""End of the rip: copy to the network disk, then opening of the films folder.

Both steps are optional ([transfer] enabled and [general] open_destination).
"""

import logging
from pathlib import Path
from urllib.parse import quote

from grinrip.config.settings import Config
from grinrip.delivery.transfer import TransferError
from grinrip.i18n import _
from grinrip.services import FileManager, NetworkCopy, UserInterface

logger = logging.getLogger("grinrip")


def copy_all(files: list[Path], config: Config, log_dir: Path, ui: UserInterface, network_copy: NetworkCopy,
             config_path: Path | None = None) -> bool:
    """Copy the films to the network disk; return False (after a message) on failure.

    The films stay on the local disk in every case. With `config_path`, the message
    offers to open the configuration editor (host, folder or key to fix).
    """
    host = config.transfer.host
    log_path = log_dir / "transfer.log"
    with ui.progress(_("Copy to {host}").format(host=host)) as window:
        for done, path in enumerate(files):
            def on_progress(fraction: float, path: Path = path, done: int = done) -> bool:
                window.update((done + fraction) / len(files) * 100,
                              _("Copying {file} to {host}: {percent}%").format(
                                  file=path.name, host=host, percent=f"{fraction * 100:.0f}"))
                return not window.cancelled

            on_progress(0.0)
            try:
                network_copy.copy(config.transfer, path, on_progress, log_path)
            except TransferError as error:
                logger.error("Copy of %s: %s", path.name, error)
                ui.show_error(_("The film is encoded, but its copy to {host} failed: {error}\n\n"
                                "It is kept here: {path}\nDetails: {log}").format(
                                    host=host, error=error, path=path, log=log_path), config_path)
                return False
            logger.info("Copied to %s: %s", host, path.name)
        window.update(100, _("Copy finished."))
    return True


def destination_location(config: Config, copied: bool) -> str:
    """Folder to show: the one on the network disk (sftp:// address) if the films were copied there."""
    if not copied:
        return str(config.destination)
    port = f":{config.transfer.port}" if config.transfer.port else ""
    return f"sftp://{config.transfer.host}{port}{quote(config.transfer.remote_path)}"


def open_destination(config: Config, copied: bool, file_manager: FileManager) -> None:
    """Open the films folder in the file manager; a failure does not matter."""
    location = destination_location(config, copied)
    try:
        file_manager.open_folder(location)
    except OSError as error:
        logger.warning("Cannot open the folder %s: %s", location, error)
        return
    logger.info("Folder opened: %s", location)
