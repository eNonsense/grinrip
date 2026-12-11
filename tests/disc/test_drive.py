"""Tests of the disc detection (drive.py), on fake mount points."""

import tempfile
import unittest
from pathlib import Path

from grinrip.disc import drive


def runner(code: int, output: str = ""):
    calls: list[list[str]] = []

    def run(args: list[str]) -> tuple[int, str]:
        calls.append(args)
        return code, output

    run.calls = calls  # type: ignore[attr-defined]
    return run


class VideoDvdTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.mount = Path(self._tmp.name) / "MON FILM"
        self.mount.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_video_dvd(self) -> None:
        (self.mount / "VIDEO_TS").mkdir()
        (self.mount / "AUDIO_TS").mkdir()
        self.assertTrue(drive.is_video_dvd(self.mount))

    def test_lowercase_video_ts(self) -> None:
        (self.mount / "video_ts").mkdir()
        self.assertTrue(drive.is_video_dvd(self.mount))

    def test_data_disc(self) -> None:
        (self.mount / "photos").mkdir()
        (self.mount / "VIDEO_TS").write_text("un fichier, pas un dossier")
        self.assertFalse(drive.is_video_dvd(self.mount))

    def test_missing_mount_point(self) -> None:
        self.assertFalse(drive.is_video_dvd(self.mount / "absent"))

    def test_find_device_with_escaped_spaces(self) -> None:
        escaped = str(self.mount).replace(" ", "\\040")
        mounts = Path(self._tmp.name) / "mounts"
        mounts.write_text(
            "/dev/sda1 / ext4 rw 0 0\n"
            f"/dev/sr0 {escaped} udf ro,nosuid 0 0\n",
            encoding="utf-8",
        )
        self.assertEqual(drive.find_device(self.mount, mounts), "/dev/sr0")
        self.assertIsNone(drive.find_device(Path("/media/autre"), mounts))


class NameTest(unittest.TestCase):
    def test_file_name_from_label(self) -> None:
        cases = {
            "PATH_OFTHE_DRAGON_SCN": "PATH_OFTHE_DRAGON_SCN",
            "  Le Grand Bleu ": "Le_Grand_Bleu",
            "AMÉLIE": "AMÉLIE",
            "A/B:C*?": "ABC",
            "...": "DVD",
            "": "DVD",
        }
        for label, expected in cases.items():
            with self.subTest(label=label):
                self.assertEqual(drive.file_name_from_label(label), expected)

    def test_disc_name_uses_label(self) -> None:
        run = runner(0, "STAR_WARS_EP4\n")
        self.assertEqual(drive.disc_name(Path("/media/x/autre"), "/dev/sr0", run), "STAR_WARS_EP4")
        self.assertEqual(run.calls[0][-1], "/dev/sr0")

    def test_disc_name_falls_back_to_mount_point(self) -> None:
        self.assertEqual(drive.disc_name(Path("/media/moi/MON FILM"), "/dev/sr0", runner(0, "\n")), "MON_FILM")
        self.assertEqual(drive.disc_name(Path("/media/moi/MON FILM"), None, runner(1)), "MON_FILM")


class EjectTest(unittest.TestCase):
    def test_eject(self) -> None:
        run = runner(0)
        self.assertTrue(drive.eject("/dev/sr0", run, pause=lambda seconds: None))
        self.assertEqual(run.calls, [["eject", "/dev/sr0"]])

    def test_eject_tried_again_with_the_error_in_the_log(self) -> None:
        run, pauses = runner(1, "eject: unable to eject"), []
        with self.assertLogs("grinrip", "WARNING") as logs:
            self.assertFalse(drive.eject("/dev/sr0", run, pause=pauses.append))
        self.assertEqual(len(run.calls), drive.EJECT_ATTEMPTS)
        self.assertEqual(pauses, [drive.EJECT_PAUSE_SECONDS] * (drive.EJECT_ATTEMPTS - 1))
        self.assertIn("attempt 1 of 3: eject: unable to eject", logs.output[0])

    def test_eject_succeeds_at_the_second_attempt(self) -> None:
        answers = [(1, ""), (0, "")]
        calls: list[list[str]] = []

        def run(args: list[str]) -> tuple[int, str]:
            calls.append(args)
            return answers.pop(0)

        with self.assertLogs("grinrip", "WARNING") as logs:
            self.assertTrue(drive.eject("/dev/sr0", run, pause=lambda seconds: None))
        self.assertEqual(len(calls), 2)
        self.assertIn("exit code 1", logs.output[0])


if __name__ == "__main__":
    unittest.main()
