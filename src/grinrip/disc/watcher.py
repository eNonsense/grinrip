"""Reaction to the optical discs reported by udisks: mount them, then start the rip.

No D-Bus here: the watcher reads the discs through a DiscMonitor (udisks.py),
starts grinrip through a RipLauncher (watch.py) and recognizes a video DVD
through the Drive (drive.py); the tests give it fakes (tests/fakes.py).

Rules:
- each new mount of a video DVD starts grinrip, as thunar-volman did: a drive
  that reloads the DVD (unmount, then mount) starts it again, which rip.py
  expects (a scan cut by the reload is redone, a refused DVD stays quiet:
  checked_scan.py, refusals.py);
- one rip at a time: a DVD mounted while a rip is running waits for its end,
  and starts then if it is still mounted;
- a disc already in a drive when the watcher starts is left alone until it is
  ejected, so that no rip question comes at each login;
- a disc that is still not mounted MOUNT_DELAY_SECONDS after its insertion is
  mounted by the watcher, once (the desktop usually mounts it first); never
  a disc unmounted after a mount, often by `eject` just before the tray
  opens: mounting it again would close the tray (seen on Linux Mint MATE,
  where the DVD was then ripped a second time);
- a video DVD for which the desktop starts grinrip itself ("Always do this"
  with "Rip with grinrip" in the window of Nemo or Caja) starts nothing here:
  one question only (system/autorun.py);
- a disc that leaves a drive is reported (on_removed): a DVD ripped but not
  ejected is then ripped again if it is inserted again (unejected.py);
- a disc without a file system (audio CD, blank disc, disc still being probed)
  is neither mounted nor ripped.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from grinrip.services import Clock, DesktopAutorun, DiscMonitor, Drive, RipLauncher

logger = logging.getLogger("grinrip.watcher")

MOUNT_DELAY_SECONDS = 3.0


@dataclass(frozen=True)
class OpticalDisc:
    """A disc in an optical drive, as udisks reports it."""

    key: str  # udisks object of the block device
    device: str  # for example /dev/sr0
    has_filesystem: bool
    mount_point: Path | None


@dataclass
class _Insertion:
    """What the watcher knows of a disc since its insertion."""

    inserted_at: float
    left_alone: bool = False  # already there when the watcher started
    mount_requested: bool = False
    was_mounted: bool = False  # mounted at least once since its insertion
    mount_point: Path | None = None  # at the previous refresh
    rip_waiting: bool = False  # mounted while another rip was running


class Watcher:
    def __init__(self, monitor: DiscMonitor, launcher: RipLauncher, drive: Drive, clock: Clock,
                 on_removed: Callable[[], None] = lambda: None, autorun: DesktopAutorun | None = None) -> None:
        self._monitor = monitor
        self._launcher = launcher
        self._drive = drive
        self._clock = clock
        self._on_removed = on_removed  # a disc left a drive (unejected.py)
        self._autorun = autorun  # None: the desktop never starts grinrip
        self._insertions: dict[str, _Insertion] = {}

    def start(self) -> None:
        """Take note of the discs already in the drives: they are left alone."""
        for disc in self._monitor.optical_discs():
            logger.info("Disc already in %s when starting: left alone until it is ejected.", disc.device)
            self._insertions[disc.key] = _Insertion(self._clock(), left_alone=True)

    def refresh(self) -> None:
        """Compare the discs with the previous state and act: called on each udisks change, and regularly."""
        discs = {disc.key: disc for disc in self._monitor.optical_discs()}
        for key in self._insertions.keys() - discs.keys():
            logger.info("Disc removed (%s).", key)
            del self._insertions[key]
            self._on_removed()
        for disc in discs.values():
            if disc.key not in self._insertions:
                logger.info("Disc inserted in %s.", disc.device)
                self._insertions[disc.key] = _Insertion(self._clock())
            insertion = self._insertions[disc.key]
            if not insertion.left_alone and disc.has_filesystem:
                self._handle(disc, insertion)

    def _handle(self, disc: OpticalDisc, insertion: _Insertion) -> None:
        newly_mounted = disc.mount_point is not None and disc.mount_point != insertion.mount_point
        insertion.mount_point = disc.mount_point
        insertion.was_mounted = insertion.was_mounted or disc.mount_point is not None
        if disc.mount_point is None:
            insertion.rip_waiting = False
            self._mount_if_late(disc, insertion)
        elif newly_mounted:
            self._on_mounted(disc.mount_point, insertion)
        elif insertion.rip_waiting and not self._launcher.is_running():
            insertion.rip_waiting = False
            logger.info("Previous rip finished: starting the rip of %s.", disc.mount_point)
            self._launcher.launch(disc.mount_point)

    def _on_mounted(self, mount_point: Path, insertion: _Insertion) -> None:
        if not self._drive.is_video_dvd(mount_point):
            logger.info("%s is not a video DVD: ignored.", mount_point)
        elif self._autorun is not None and self._autorun.starts_grinrip():
            logger.info("Video DVD mounted on %s: the desktop starts grinrip itself.", mount_point)
        elif self._launcher.is_running():
            logger.info("Video DVD mounted on %s while a rip is running: waiting for its end.", mount_point)
            insertion.rip_waiting = True
        else:
            logger.info("Video DVD mounted on %s: starting the rip.", mount_point)
            self._launcher.launch(mount_point)

    def _mount_if_late(self, disc: OpticalDisc, insertion: _Insertion) -> None:
        if insertion.mount_requested or insertion.was_mounted \
                or self._clock() - insertion.inserted_at < MOUNT_DELAY_SECONDS:
            return
        insertion.mount_requested = True
        logger.info("%s is not mounted by the desktop: asking udisks to mount it.", disc.device)
        self._monitor.mount(disc.key)
