"""Check, before the rip question, that the planned copy to the network disk will be possible."""

import logging
from pathlib import Path

from grinrip.config.settings import Config
from grinrip.delivery.transfer import TransferError
from grinrip.i18n import _
from grinrip.services import NetworkCopy

logger = logging.getLogger("grinrip")


class RemoteUnreachable(Exception):
    """Copy enabled but network disk unreachable; the message explains what to do."""


def check_remote(config: Config, config_path: Path, network_copy: NetworkCopy) -> None:
    """Raise RemoteUnreachable if the network disk of the copy cannot be reached."""
    try:
        network_copy.check(config.transfer)
    except TransferError as error:
        logger.error("Network disk check: %s", error)
        raise RemoteUnreachable(_(
            "The DVD was not ripped: the copy to the network disk is enabled, but {error}\n\n"
            "To rip this DVD, with \"Edit configuration\" (Network copy tab)\n"
            "or in the [transfer] section of {config_path}:\n"
            "• either disable the copy: enabled = no;\n"
            "• or fix host, port and remote_path, then check the SSH key.\n"
            "Then insert the DVD again."
        ).format(error=error, config_path=config_path)) from error
    logger.info("Network disk reachable: %s:%s", config.transfer.host, config.transfer.remote_path)
