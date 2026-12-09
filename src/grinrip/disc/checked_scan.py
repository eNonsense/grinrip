"""Scan of a DVD that the drive may reload in the middle of reading.

Some drives "reload" a protected DVD: the system unmounts it then mounts it
again, and the user service starts grinrip again (watcher.py). A scan made in
the meantime fails or stops halfway (missing titles, wrong main film): it is discarded,
and the next launch, after the remount, does the work.
"""

from collections.abc import Callable
from pathlib import Path

from grinrip.disc.scan import ScanError, ScanResult
from grinrip.services import Drive, HandBrake


class DiscVanished(Exception):
    """DVD unmounted during the scan: its result is not reliable."""


def scan_present_disc(mount_point: Path, handbrake: HandBrake, drive: Drive,
                      cancelled: Callable[[], bool]) -> ScanResult:
    """Scan the DVD; raise DiscVanished if it was unmounted in the meantime (truncated result or failure),
    ScanCancelled if `cancelled()` became true ("Ignore" in the preparation window)."""
    try:
        scan = handbrake.scan(mount_point, cancelled)
    except ScanError as error:
        if not drive.is_video_dvd(mount_point):
            raise DiscVanished(str(error)) from error
        raise
    if not drive.is_video_dvd(mount_point):
        raise DiscVanished("scan finished without the disc")
    return scan
