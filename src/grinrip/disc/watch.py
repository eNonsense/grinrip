"""Watch command: started by the user service, it starts grinrip when a video DVD is inserted.

It connects the watcher (watcher.py) to udisks (udisks.py) and to the real
drive, then waits in a GLib main loop. Its log goes to the standard error,
which the user service sends to the journal (journalctl --user -u grinrip);
the rips it starts write theirs there too, in addition to grinrip.log.
"""

import logging
import signal
import subprocess
import sys
import time
from pathlib import Path

from gi.repository import GLib

from grinrip.config.settings import ensure_config_file
from grinrip.disc.drive import SystemDrive
from grinrip.disc.udisks import Udisks
from grinrip.disc.unejected import forget_unejected
from grinrip.disc.watcher import Watcher
from grinrip.system.autorun_settings import DesktopAutorun
from grinrip.system.desktop import grinrip_command
from grinrip.system.logs import default_log_dir

logger = logging.getLogger("grinrip.watcher")

EXIT_OK = 0
EXIT_NO_UDISKS = 1
REFRESH_SECONDS = 1  # also catches the delay before mounting a disc that the desktop does not mount


class RipProcess:
    """Starts "grinrip rip" (RipLauncher interface of services.py), one rip at a time."""

    def __init__(self, config_path: Path) -> None:
        self._config_path = config_path
        self._process: subprocess.Popen | None = None

    def launch(self, mount_point: Path) -> None:
        command = grinrip_command(self._config_path, "rip", str(mount_point))
        self._process = subprocess.Popen(command, stdin=subprocess.DEVNULL)

    def is_running(self) -> bool:
        """True while the last rip started has not finished (also collects its exit status)."""
        return self._process is not None and self._process.poll() is None


def run_watch(config_path: Path) -> int:
    _log_to_stderr()
    if ensure_config_file(config_path):  # first session after the installation
        logger.info("Configuration created with the default values: %s", config_path)
    try:
        udisks = Udisks()
    except GLib.Error as error:
        logger.error("udisks is unreachable: %s", error.message)
        return EXIT_NO_UDISKS
    watcher = Watcher(udisks, RipProcess(config_path), SystemDrive(), time.time,
                      on_removed=lambda: forget_unejected(default_log_dir()), autorun=DesktopAutorun())
    watcher.start()
    udisks.on_change(lambda: _refresh(watcher))
    GLib.timeout_add_seconds(REFRESH_SECONDS, lambda: _refresh(watcher) or True)
    loop = GLib.MainLoop()
    for number in (signal.SIGTERM, signal.SIGINT):
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, number, lambda: loop.quit() or False)
    logger.info("Waiting for DVDs.")
    loop.run()
    logger.info("Stopped.")
    return EXIT_OK


def _refresh(watcher: Watcher) -> None:
    """Refresh the watcher; an unexpected error is logged without stopping the watch."""
    try:
        watcher.refresh()
    except Exception:
        logger.exception("Unexpected error while handling the discs")


def _log_to_stderr() -> None:
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
