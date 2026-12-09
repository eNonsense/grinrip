"""Tests of the mkvmerge command (encoding/mux.py)."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from grinrip.encoding.encode import EncodeError
from grinrip.encoding.mux import MkvMerge, SubtitleFile, mux_command


class MuxCommandTest(unittest.TestCase):
    def test_film_then_each_track_with_its_flags(self) -> None:
        subtitles = [SubtitleFile(Path("/log/subtitles_1.idx"), "French", "fr", False, False),
                     SubtitleFile(Path("/log/subtitles_2.idx"), "English (forced)", "en", True, True)]
        command = mux_command(Path("/films/.FILM.video.mkv"), subtitles, Path("/films/FILM.mkv.part"))
        self.assertEqual(command, [
            "mkvmerge", "--output", "/films/FILM.mkv.part", "--no-subtitles", "/films/.FILM.video.mkv",
            "--language", "0:fr", "--track-name", "0:French", "--default-track-flag", "0:no",
            "--forced-display-flag", "0:no", "/log/subtitles_1.idx",
            "--language", "0:en", "--track-name", "0:English (forced)", "--default-track-flag", "0:yes",
            "--forced-display-flag", "0:yes", "/log/subtitles_2.idx",
        ])


class MkvMergeTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.log = Path(self._tmp.name) / "mkvmerge.log"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_with(self, code: int) -> None:
        with mock.patch("subprocess.run", return_value=mock.Mock(returncode=code)):
            MkvMerge().mux(["mkvmerge"], self.log)

    def test_warnings_are_not_a_failure(self) -> None:
        self.run_with(0)
        self.run_with(1)

    def test_failure(self) -> None:
        with self.assertRaisesRegex(EncodeError, "code 2"):
            self.run_with(2)

    def test_missing(self) -> None:
        with mock.patch("subprocess.run", side_effect=FileNotFoundError), self.assertRaisesRegex(EncodeError, "mkvtoolnix"):
            MkvMerge().mux(["mkvmerge"], self.log)


if __name__ == "__main__":
    unittest.main()
