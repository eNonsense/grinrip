"""Tests of the reaction to the udisks events (watcher.py), with a fake udisks, drive and launcher."""

import unittest
from pathlib import Path

from grinrip.disc.watcher import MOUNT_DELAY_SECONDS, OpticalDisc, Watcher
from tests.fakes import FakeClock, FakeDesktopAutorun, FakeDiscMonitor, FakeDrive, FakeRipLauncher

KEY = "/org/freedesktop/UDisks2/block_devices/sr0"
MOUNT_POINT = Path("/media/user/FILM")


def disc(mount_point: Path | None = MOUNT_POINT, has_filesystem: bool = True) -> OpticalDisc:
    return OpticalDisc(KEY, "/dev/sr0", has_filesystem, mount_point)


class WatcherTest(unittest.TestCase):
    def setUp(self) -> None:
        self.monitor = FakeDiscMonitor()
        self.launcher = FakeRipLauncher()
        self.drive = FakeDrive("FILM")
        self.clock = FakeClock()
        self.autorun = FakeDesktopAutorun()
        self.watcher = Watcher(self.monitor, self.launcher, self.drive, self.clock, autorun=self.autorun)
        self.watcher.start()

    def change(self, *discs: OpticalDisc, wait: float = 0.0) -> None:
        """udisks now reports these discs, `wait` seconds later."""
        self.monitor.discs = list(discs)
        self.clock.now += wait
        self.watcher.refresh()

    def test_video_dvd_mounted_by_the_desktop_starts_one_rip(self) -> None:
        self.change(disc(mount_point=None))
        self.change(disc())
        self.change(disc(), wait=60)
        self.assertEqual(self.launcher.launched, [MOUNT_POINT])
        self.assertEqual(self.monitor.mount_requests, [])

    def test_desktop_starting_grinrip_itself_starts_no_rip_here(self) -> None:
        self.autorun.starts = True
        self.change(disc())
        self.assertEqual(self.launcher.launched, [])

    def test_dvd_left_unmounted_is_mounted_after_the_delay(self) -> None:
        self.change(disc(mount_point=None))
        self.change(disc(mount_point=None), wait=MOUNT_DELAY_SECONDS - 1)
        self.assertEqual(self.monitor.mount_requests, [])
        self.change(disc(mount_point=None), wait=1)
        self.assertEqual(self.monitor.mount_requests, [KEY])
        self.watcher.refresh()  # udisks reports the new mount point
        self.assertEqual(self.launcher.launched, [Path("/media/user/sr0")])

    def test_failed_mount_is_not_asked_again(self) -> None:
        self.monitor.mounts_work = False
        self.change(disc(mount_point=None), wait=MOUNT_DELAY_SECONDS)
        self.change(disc(mount_point=None), wait=MOUNT_DELAY_SECONDS)
        self.change(disc(mount_point=None), wait=MOUNT_DELAY_SECONDS)
        self.assertEqual(self.monitor.mount_requests, [KEY])
        self.assertEqual(self.launcher.launched, [])

    def test_dvd_unmounted_by_the_ejection_is_not_mounted_again(self) -> None:
        self.change(disc())
        self.change(disc(mount_point=None), wait=MOUNT_DELAY_SECONDS)  # eject unmounted it, tray not open yet
        self.change(disc(mount_point=None), wait=MOUNT_DELAY_SECONDS)
        self.assertEqual(self.monitor.mount_requests, [])
        self.assertEqual(self.launcher.launched, [MOUNT_POINT])

    def test_audio_cd_is_neither_mounted_nor_ripped(self) -> None:
        self.change(disc(mount_point=None, has_filesystem=False))
        self.change(disc(mount_point=None, has_filesystem=False), wait=60)
        self.assertEqual(self.monitor.mount_requests, [])
        self.assertEqual(self.launcher.launched, [])

    def test_dvd_still_being_probed_is_ripped_once_its_file_system_appears(self) -> None:
        self.change(disc(mount_point=None, has_filesystem=False))
        self.change(disc())
        self.assertEqual(self.launcher.launched, [MOUNT_POINT])

    def test_data_disc_is_not_ripped(self) -> None:
        self.drive.video_dvd = False
        self.change(disc())
        self.assertEqual(self.launcher.launched, [])

    def test_ejected_then_inserted_again_starts_a_new_rip(self) -> None:
        self.change(disc())
        self.launcher.running = False  # the rip ended
        self.change()
        self.change(disc())
        self.assertEqual(self.launcher.launched, [MOUNT_POINT, MOUNT_POINT])

    def test_dvd_remounted_by_the_drive_starts_grinrip_again(self) -> None:
        self.change(disc())
        self.launcher.running = False  # "No", or a scan cut by the reload: rip.py decides what to do
        self.change(disc(mount_point=None))
        self.change(disc())
        self.assertEqual(self.launcher.launched, [MOUNT_POINT, MOUNT_POINT])

    def test_dvd_remounted_during_a_rip_waits_for_its_end(self) -> None:
        self.change(disc())
        self.change()  # the drive reloads the DVD: it disappears for a moment
        self.change(disc())
        self.change(disc(), wait=60)
        self.assertEqual(self.launcher.launched, [MOUNT_POINT])
        self.launcher.running = False
        self.change(disc())
        self.change(disc())
        self.assertEqual(self.launcher.launched, [MOUNT_POINT, MOUNT_POINT])

    def test_waiting_rip_is_dropped_if_the_dvd_is_unmounted(self) -> None:
        self.change(disc())
        self.change(disc(mount_point=None))
        self.change(disc())  # rip still running: waits
        self.change(disc(mount_point=None))
        self.launcher.running = False
        self.change(disc(mount_point=None))
        self.assertEqual(self.launcher.launched, [MOUNT_POINT])

    def test_dvd_inserted_during_a_rip_in_another_drive_waits(self) -> None:
        self.change(disc())
        other = OpticalDisc("/org/freedesktop/UDisks2/block_devices/sr1", "/dev/sr1", True, Path("/media/user/B"))
        self.change(disc(), other)
        self.launcher.running = False
        self.change(disc(), other)
        self.assertEqual(self.launcher.launched, [MOUNT_POINT, Path("/media/user/B")])

    def test_disc_present_at_start_is_left_alone_until_ejected(self) -> None:
        self.monitor.discs = [disc(mount_point=None)]
        watcher = Watcher(self.monitor, self.launcher, self.drive, self.clock)
        watcher.start()
        self.clock.now += 60
        watcher.refresh()
        self.monitor.discs = [disc()]
        watcher.refresh()
        self.assertEqual((self.monitor.mount_requests, self.launcher.launched), ([], []))
        self.monitor.discs = []
        watcher.refresh()
        self.monitor.discs = [disc()]
        watcher.refresh()
        self.assertEqual(self.launcher.launched, [MOUNT_POINT])


class RemovalTest(unittest.TestCase):
    def test_removal_reported(self) -> None:
        monitor, clock, removals = FakeDiscMonitor(), FakeClock(), []
        watcher = Watcher(monitor, FakeRipLauncher(), FakeDrive("FILM"), clock, on_removed=lambda: removals.append(1))
        watcher.start()
        monitor.discs = [disc()]
        watcher.refresh()
        watcher.refresh()
        self.assertEqual(removals, [])
        monitor.discs = []
        watcher.refresh()
        self.assertEqual(removals, [1])


if __name__ == "__main__":
    unittest.main()
