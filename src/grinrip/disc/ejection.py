"""End of the rip on the drive side: ejection of the DVD, and the error message after a failure."""

import logging
from pathlib import Path

from grinrip.i18n import _
from grinrip.services import Drive, UserInterface

logger = logging.getLogger("grinrip")


def eject_disc(drive: Drive, device: str) -> bool:
    if drive.eject(device):
        logger.info("DVD ejected.")
        return True
    logger.warning("Ejection failed: %s", device)
    return False


def report_failure(ui: UserInterface, drive: Drive, device: str | None, message: str, log_file: Path,
                   config_path: Path | None = None) -> None:
    """Eject the DVD and explain the failure; with `config_path`, offer to open the configuration editor."""
    ejected = device is not None and eject_disc(drive, device)
    text = (_("{message}\n\nThe DVD has been ejected.\nDetails: {log}") if ejected
            else _("{message}\n\nDetails: {log}"))
    ui.show_error(text.format(message=message, log=log_file), config_path)


def report_removed_disc(ui: UserInterface, log_file: Path) -> None:
    """The DVD left the drive during the rip (tray opened): HandBrake or the reading failed for that reason."""
    ui.show_error(_("The rip stopped: the DVD was removed from the drive.\n\nDetails: {log}").format(log=log_file))
