"""Tests de l'encodage (encode_command.py, encode.py), avec un faux HandBrakeCLI."""

import io
import tempfile
import unittest
from pathlib import Path

from grinrip.encode import EncodeCancelled, EncodeError, EncodeProgress, encode_to, progress_values
from grinrip.encode_command import build_command
from grinrip.scan import AudioTrack, SubtitleTrack
from grinrip.subtitles import SubtitleOutput
from grinrip.tracks import TrackSelection

MOUNT = Path("/media/moi/FILM")
OUTPUT = Path("/films/FILM.mkv.part")


def option(command: list[str], name: str) -> str:
    return command[command.index(name) + 1]


class BuildCommandTest(unittest.TestCase):
    def setUp(self) -> None:
        self.selection = TrackSelection(
            audio=(AudioTrack(3, "ko", 6, False, False, ""), AudioTrack(1, "fr", 2, False, False, "")),
            subtitles=(
                SubtitleOutput(SubtitleTrack(2, "fr", False, False, False, "")),
                SubtitleOutput(SubtitleTrack(4, "en", True, False, False, "")),
                SubtitleOutput(SubtitleTrack(6, "ko", False, False, False, ""), forced_only=True, default=True),
                SubtitleOutput(SubtitleTrack(2, "fr", False, False, False, ""), forced_only=True),
            ),
        )

    def test_general_options(self) -> None:
        command = build_command(MOUNT, 4, self.selection, "Fast 1080p30", "veryfast", OUTPUT)
        self.assertEqual(command[0], "HandBrakeCLI")
        self.assertEqual(option(command, "--input"), str(MOUNT))
        self.assertEqual(option(command, "--title"), "4")
        self.assertEqual(option(command, "--format"), "av_mkv")
        self.assertEqual(option(command, "--encoder-preset"), "veryfast")
        self.assertEqual(option(command, "--output"), str(OUTPUT))
        # Le preset doit précéder les options qui le corrigent.
        self.assertLess(command.index("--preset"), command.index("--format"))
        self.assertNotIn("--stop-at", command)

    def test_audio_in_selected_order_as_stereo(self) -> None:
        command = build_command(MOUNT, 1, self.selection, "Fast 1080p30", "veryfast", OUTPUT)
        self.assertEqual(option(command, "--audio"), "3,1")
        self.assertEqual(option(command, "--aname"), "Coréen,Français")
        self.assertEqual(option(command, "--mixdown"), "stereo,stereo")
        self.assertEqual(option(command, "--aencoder"), "av_aac,av_aac")

    def test_subtitles_never_burned_forced_of_vo_by_default(self) -> None:
        command = build_command(MOUNT, 1, self.selection, "Fast 1080p30", "veryfast", OUTPUT)
        self.assertEqual(option(command, "--subtitle"), "2,4,6,2")  # la piste 2 sert deux fois
        self.assertEqual(option(command, "--subname"), "Français,Anglais (malentendants),Coréen (forcés),Français (forcés)")
        self.assertIn("--subtitle-burned=none", command)
        # Positions dans la liste --subtitle, et non numéros de piste du DVD.
        self.assertIn("--subtitle-forced=3,4", command)
        self.assertIn("--subtitle-default=3", command)

    def test_no_default_without_forced_vo(self) -> None:
        selection = TrackSelection(self.selection.audio, self.selection.subtitles[:2])
        command = build_command(MOUNT, 1, selection, "Fast 1080p30", "veryfast", OUTPUT)
        self.assertIn("--subtitle-default=none", command)
        self.assertFalse(any(arg.startswith("--subtitle-forced") for arg in command))

    def test_no_tracks(self) -> None:
        command = build_command(MOUNT, 1, TrackSelection((), ()), "Fast 1080p30", "veryfast", OUTPUT)
        self.assertEqual(option(command, "--audio"), "none")
        self.assertEqual(option(command, "--subtitle"), "none")

    def test_excerpt(self) -> None:
        command = build_command(MOUNT, 1, self.selection, "Fast 1080p30", "veryfast", OUTPUT, stop_after_seconds=60)
        self.assertEqual(option(command, "--stop-at"), "seconds:60")


class ProgressTest(unittest.TestCase):
    def test_parses_carriage_returns_and_tasks(self) -> None:
        output = (
            b"Encoding: task 1 of 1, 0.50 %\rEncoding: task 1 of 1, 42.17 % (130.2 fps, avg 128.9 fps, ETA 00h03m12s)"
            b"\rbruit\nEncoding: task 1 of 3, 50.00 %\rEncoding: task 2 of 3, 50.00 %\n"
        )
        percents = [round(p.percent, 2) for p in progress_values(io.BytesIO(output))]
        self.assertEqual(percents, [0.5, 42.17, 16.67, 50.0])

    def test_subtitle_scan_counts_for_a_tenth(self) -> None:
        """2 tâches : recherche rapide des sous-titres forcés, puis encodage."""
        output = b"Encoding: task 1 of 2, 50.00 %\rEncoding: task 2 of 2, 0.00 %\rEncoding: task 2 of 2, 50.00 %\r"
        self.assertEqual(list(progress_values(io.BytesIO(output))),
                         [EncodeProgress(5.0, scanning=True), EncodeProgress(10.0), EncodeProgress(55.0)])


class FakeHandBrake:
    """Faux processus : écrit le fichier de sortie, puis affiche sa progression."""

    def __init__(self, code: int = 0, writes_file: bool = True) -> None:
        self.code = code
        self.writes_file = writes_file
        self.terminated = False

    def __call__(self, command: list[str], log) -> "FakeHandBrake":
        if self.writes_file:
            Path(command[-1]).write_bytes(b"mkv")
        self.stdout = io.BytesIO(b"".join(f"Encoding: task 1 of 1, {p}.00 %\r".encode() for p in (10, 50, 90)))
        return self

    def terminate(self) -> None:
        self.terminated = True

    def wait(self) -> int:
        return self.code


class EncodeToTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.final = Path(self._tmp.name) / "films" / "FILM.mkv"
        self.partial = self.final.with_name("FILM.mkv.part")
        self.seen: list[float] = []

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def encode(self, fake: FakeHandBrake, cancel_at: float = 101) -> None:
        def on_progress(progress: EncodeProgress) -> bool:
            self.seen.append(progress.percent)
            return progress.percent < cancel_at

        encode_to(lambda output: ["HandBrakeCLI", str(output)], self.final, on_progress, start=fake)

    def test_success_renames_partial_file(self) -> None:
        self.encode(FakeHandBrake())
        self.assertEqual(self.seen, [10, 50, 90])
        self.assertTrue(self.final.exists())
        self.assertFalse(self.partial.exists())

    def test_failure_removes_partial_file(self) -> None:
        with self.assertRaises(EncodeError):
            self.encode(FakeHandBrake(code=3))
        self.assertFalse(self.final.exists() or self.partial.exists())

    def test_no_output_is_an_error(self) -> None:
        with self.assertRaises(EncodeError):
            self.encode(FakeHandBrake(writes_file=False))

    def test_cancel_stops_handbrake(self) -> None:
        fake = FakeHandBrake()
        with self.assertRaises(EncodeCancelled):
            self.encode(fake, cancel_at=50)
        self.assertTrue(fake.terminated)
        self.assertEqual(self.seen, [10, 50])
        self.assertFalse(self.final.exists() or self.partial.exists())


if __name__ == "__main__":
    unittest.main()
