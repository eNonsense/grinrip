"""A DVD that the system mounts again after its rip or its refusal (unejected.py, refusals.py).

Some drives reload the disc, and the desktop mounts it again: the user service
then starts grinrip once more. Such a DVD asks nothing again: ripped but not
ejected, it is ejected again; refused a moment ago, it stays quiet.
"""

import logging
from enum import Enum
from pathlib import Path

from grinrip.disc.ejection import eject_disc
from grinrip.disc.refusals import recently_refused
from grinrip.disc.unejected import forget_unejected, ripped_and_unejected
from grinrip.services import Services

logger = logging.getLogger("grinrip")


class Remembered(Enum):
    RIPPED = "ripped"  # ejected again
    REFUSED = "refused"


def remembered_disc(name: str, device: str | None, services: Services, log_dir: Path) -> Remembered | None:
    """What grinrip remembers of this DVD, after ejecting it again if it was ripped; None if nothing."""
    if ripped_and_unejected(log_dir, name, services.clock()):
        logger.info("DVD \"%s\" already ripped, not ejected (disc remounted by the system): ejecting it again.", name)
        if device is not None and eject_disc(services.drive, device):
            forget_unejected(log_dir)
        return Remembered.RIPPED
    if recently_refused(log_dir, name, services.clock()):
        logger.info("DVD \"%s\" refused recently (disc remounted by the system): stopping.", name)
        return Remembered.REFUSED
    return None
