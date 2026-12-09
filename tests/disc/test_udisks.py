"""Tests of the reading of the udisks objects (udisks.py), without D-Bus."""

import unittest
from pathlib import Path

from grinrip.disc.udisks import BLOCK, DRIVE, FILESYSTEM, Objects, optical_discs
from grinrip.disc.watcher import OpticalDisc

DVD_DRIVE = "/org/freedesktop/UDisks2/drives/HL_DT_ST_DVDRAM"
SSD = "/org/freedesktop/UDisks2/drives/NVMe_SSD"
SR0 = "/org/freedesktop/UDisks2/block_devices/sr0"
NVME = "/org/freedesktop/UDisks2/block_devices/nvme0n1p2"


def ay(text: str) -> list[int]:
    """A udisks path as PyGObject unpacks it: bytes ending with a null byte."""
    return list(text.encode() + b"\0")


def objects(media: bool = True, filesystem: bool = True, mount_points: tuple[str, ...] = ()) -> Objects:
    sr0: dict[str, dict[str, object]] = {BLOCK: {"Device": ay("/dev/sr0"), "Drive": DVD_DRIVE}}
    if filesystem:
        sr0[FILESYSTEM] = {"MountPoints": [ay(point) for point in mount_points]}
    return {
        DVD_DRIVE: {DRIVE: {"Optical": media, "MediaAvailable": media, "MediaRemovable": True}},
        SSD: {DRIVE: {"Optical": False, "MediaAvailable": True}},
        SR0: sr0,
        NVME: {BLOCK: {"Device": ay("/dev/nvme0n1p2"), "Drive": SSD}, FILESYSTEM: {"MountPoints": [ay("/")]}},
    }


class OpticalDiscsTest(unittest.TestCase):
    def test_mounted_dvd(self) -> None:
        self.assertEqual(optical_discs(objects(mount_points=("/media/user/FILM ÉTÉ",))),
                         [OpticalDisc(SR0, "/dev/sr0", True, Path("/media/user/FILM ÉTÉ"))])

    def test_dvd_not_mounted_yet(self) -> None:
        self.assertEqual(optical_discs(objects()), [OpticalDisc(SR0, "/dev/sr0", True, None)])

    def test_audio_cd_has_no_file_system(self) -> None:
        self.assertEqual(optical_discs(objects(filesystem=False)), [OpticalDisc(SR0, "/dev/sr0", False, None)])

    def test_empty_drive_and_other_disks_are_left_out(self) -> None:
        self.assertEqual(optical_discs(objects(media=False, filesystem=False)), [])

    def test_block_device_without_drive(self) -> None:
        self.assertEqual(optical_discs({"/org/freedesktop/UDisks2/block_devices/loop0":
                                        {BLOCK: {"Device": ay("/dev/loop0"), "Drive": "/"}}}), [])


if __name__ == "__main__":
    unittest.main()
