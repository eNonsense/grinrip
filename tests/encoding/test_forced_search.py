"""Tests of the search for forced subtitles (forced_search.py), with logs of real DVDs."""

import io
import tempfile
import unittest
from pathlib import Path

from grinrip.encoding.encode import EncodeCancelled, EncodeError
from grinrip.encoding.forced_search import parse_search_log, search_command, search_forced
from grinrip.tracks.subtitles import ForcedTrack
from tests import FIXTURES

PRESET = ["--preset-import-file", "/cache/preset.json", "--preset", "grinrip"]


class ParseTest(unittest.TestCase):
    def test_dedicated_track(self) -> None:
        """Deadpool: DVD track 15, a single subtitle, not flagged: kept whole."""
        text = (FIXTURES / "handbrake_search_deadpool.log").read_text(encoding="utf-8")
        self.assertEqual(parse_search_log(text), ForcedTrack(number=15, flagged_only=False))

    def test_nothing_found(self) -> None:
        """Star Wars V: the commentary subtitles (15 % of the film) are not taken for forced ones."""
        text = (FIXTURES / "handbrake_search_star_wars.log").read_text(encoding="utf-8")
        self.assertIsNone(parse_search_log(text))

    def test_star_wars_episode_vi(self) -> None:
        """Dedicated forced tracks flagged on the DVD: HandBrake picks "Letterbox" in English and, in French,
        the full track for a single flagged image. grinrip therefore does not search these languages."""
        text = (FIXTURES / "handbrake_search_star_wars_vi.log").read_text(encoding="utf-8")
        english, french = text.split("[08:39:10]  * Foreign Audio Search", 1)
        self.assertEqual(parse_search_log(english), ForcedTrack(number=16, flagged_only=False))
        self.assertEqual(parse_search_log(french), ForcedTrack(number=3, flagged_only=True))

    def test_flagged_images(self) -> None:
        text = ("Subtitle track 2 (id 0x22bd) 'Francais [VOBSUB]': 1200 hits (14 forced)\n"
                "Found a subtitle candidate with id 0x22BD\n")
        self.assertEqual(parse_search_log(text), ForcedTrack(number=3, flagged_only=True))


class CommandTest(unittest.TestCase):
    def test_search_in_the_language_of_one_audio_track(self) -> None:
        command = search_command(Path("/media/DVD"), 23, 2, PRESET, Path("/cache/x.mkv"))
        self.assertEqual(command[command.index("--audio") + 1], "2")
        self.assertEqual(command[command.index("--subtitle") + 1], "scan")
        self.assertIn("--subtitle-burned=none", command)
        self.assertLess(command.index("--preset-import-file"), command.index("--audio"))
        self.assertNotIn("--stop-at", command)
        self.assertIn("seconds:60", search_command(Path("/m"), 1, 1, PRESET, Path("/x"), 60))


class FakeHandBrake:
    """Fake HandBrakeCLI: writes `log` to the log, prints `progress`, then exits with `code`."""

    def __init__(self, progress: bytes, log: str = "", code: int = 0) -> None:
        self.progress, self.log, self.code = progress, log, code
        self.terminated = False

    def __call__(self, command: list[str], log_file) -> "FakeHandBrake":
        Path(command[command.index("--output") + 1]).write_bytes(b"")
        log_file.write(self.log.encode())
        log_file.flush()
        self.stdout = io.BytesIO(self.progress)
        return self

    def poll(self) -> int | None:
        return None if not self.terminated else -15

    def terminate(self) -> None:
        self.terminated = True

    def wait(self) -> int:
        return -15 if self.terminated else self.code


class SearchTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.output, self.log = tmp / "recherche.mkv", tmp / "handbrake.log"
        self.log.write_text("Found a subtitle candidate with id 0x99\n", encoding="utf-8")  # previous rip
        self.command = search_command(Path("/media/DVD"), 23, 1, PRESET, self.output)
        self.seen: list[float] = []

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def search(self, fake: FakeHandBrake, keep_going: bool = True):
        return search_forced(self.command, self.output, self.log,
                             lambda percent: self.seen.append(percent) or keep_going, fake)

    def test_stops_when_encoding_starts(self) -> None:
        log = (FIXTURES / "handbrake_search_deadpool.log").read_text(encoding="utf-8")
        fake = FakeHandBrake(b"Encoding: task 1 of 2, 40.00 %\rEncoding: task 1 of 2, 90.00 %\r"
                             b"Encoding: task 2 of 2, 0.10 %\r", log)
        self.assertEqual(self.search(fake), ForcedTrack(15, False))
        self.assertTrue(fake.terminated)
        self.assertEqual(self.seen, [40.0, 90.0])
        self.assertFalse(self.output.exists())

    def test_only_this_search_is_read_from_the_log(self) -> None:
        fake = FakeHandBrake(b"Encoding: task 1 of 1, 0.10 %\r", "No candidate detected during subtitle scan\n")
        self.assertIsNone(self.search(fake))  # no search task: no track in this language

    def test_cancel(self) -> None:
        fake = FakeHandBrake(b"Encoding: task 1 of 2, 10.00 %\r")
        with self.assertRaises(EncodeCancelled):
            self.search(fake, keep_going=False)
        self.assertTrue(fake.terminated)
        self.assertFalse(self.output.exists())

    def test_failure(self) -> None:
        with self.assertRaisesRegex(EncodeError, "code 3"):
            self.search(FakeHandBrake(b"", code=3))


if __name__ == "__main__":
    unittest.main()
