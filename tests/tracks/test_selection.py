"""Tests of the track selection (tracks/selection.py): one test per rule of the brief."""

import tempfile
import unittest
from pathlib import Path

from grinrip.config.settings import load_config
from grinrip.disc.scan import AudioTrack, Title, parse_scan_output
from grinrip.tracks.selection import select_audio, select_tracks
from tests import FIXTURES



def a(number: int, language: str, channels: int = 2, commentary: bool = False, described: bool = False) -> AudioTrack:
    return AudioTrack(number, language, channels, commentary, described, "")


def audio_numbers(audio: tuple[AudioTrack, ...], vo: str, dub: str = "fr", fallback: str = "en") -> list[int]:
    return [t.number for t in select_audio(audio, vo, dub, fallback)]


class AudioTest(unittest.TestCase):
    def test_vo_first_then_french(self) -> None:
        self.assertEqual(audio_numbers((a(1, "fr"), a(2, "en"), a(3, "ko")), vo="ko"), [3, 1])

    def test_english_vo_is_not_duplicated(self) -> None:
        self.assertEqual(audio_numbers((a(1, "fr"), a(2, "en")), vo="en"), [2, 1])

    def test_french_vo_keeps_only_french(self) -> None:
        self.assertEqual(audio_numbers((a(1, "fr"), a(2, "en"), a(3, "de")), vo="fr"), [1])

    def test_no_french_track_adds_english(self) -> None:
        self.assertEqual(audio_numbers((a(1, "es"), a(2, "en"), a(3, "de")), vo="es"), [1, 2])

    def test_no_french_and_english_vo(self) -> None:
        self.assertEqual(audio_numbers((a(1, "de"), a(2, "en")), vo="en"), [2])

    def test_no_french_no_english(self) -> None:
        self.assertEqual(audio_numbers((a(1, "ja"), a(2, "de")), vo="ja"), [1])

    def test_commentary_and_audio_description_excluded(self) -> None:
        audio = (a(1, "en", commentary=True), a(2, "fr", described=True), a(3, "en"), a(4, "fr"))
        self.assertEqual(audio_numbers(audio, vo="en"), [3, 4])

    def test_first_track_of_each_language(self) -> None:
        """A later stereo track of the same language is often an unflagged commentary."""
        audio = (a(1, "en", 6), a(2, "en", 2), a(3, "fr", 6), a(4, "fr", 2))
        self.assertEqual(audio_numbers(audio, vo="en"), [1, 3])

    def test_surround_kept_when_only_one_for_its_language(self) -> None:
        audio = (a(1, "en", 6), a(2, "fr", 2), a(3, "fr", 6))
        self.assertEqual(audio_numbers(audio, vo="en"), [1, 2])

    def test_one_track_per_language(self) -> None:
        self.assertEqual(audio_numbers((a(1, "fr"), a(2, "fr"), a(3, "en")), vo="en"), [3, 1])

    def test_configured_languages(self) -> None:
        audio = (a(1, "fr"), a(2, "de"), a(3, "en"))
        self.assertEqual(audio_numbers(audio, vo="en", dub="de", fallback="fr"), [3, 2])

    def test_never_silent(self) -> None:
        self.assertEqual(audio_numbers((a(1, "und"),), vo="ko"), [1])
        self.assertEqual(audio_numbers((a(1, "en", commentary=True),), vo="en"), [1])
        self.assertEqual(audio_numbers((), vo="en"), [])


class RealDvdTest(unittest.TestCase):
    def test_frozen_closed_captions(self) -> None:
        """La Reine des Neiges: the English subtitles are closed captions only.

        With hearing_impaired = no, they are not kept whole, but the forced
        ones of the English audio are still searched in them.
        """
        scan = parse_scan_output((FIXTURES / "scan_frozen.txt").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config"
            path.write_text("[subtitles]\nhearing_impaired = no\n", encoding="utf-8")
            config = load_config(path)
        selection = select_tracks(scan.main_title(), "en", config)
        self.assertEqual([(t.number, t.language) for t in selection.audio], [(1, "en"), (2, "fr")])
        self.assertEqual(
            [(o.source.number, o.source.language, o.forced_only, o.default) for o in selection.subtitles],
            [(3, "fr", False, False), (1, "en", True, True), (3, "fr", True, False)],
        )

    def test_easy_rider_unflagged_commentary(self) -> None:
        """English 5.1 (track 1), then an English stereo commentary flagged nowhere (track 6)."""
        scan = parse_scan_output((FIXTURES / "scan_easy_rider.txt").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            config = load_config(Path(tmp) / "absent")  # default values
        selection = select_tracks(scan.main_title(), "en", config)
        self.assertEqual([(t.number, t.language) for t in selection.audio], [(1, "en"), (2, "fr")])

    def test_path_of_the_dragon(self) -> None:
        scan = parse_scan_output((FIXTURES / "scan_path_of_the_dragon.txt").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            config = load_config(Path(tmp) / "absent")  # default values
        selection = select_tracks(scan.main_title(), "en", config)
        self.assertEqual([(t.number, t.language) for t in selection.audio], [(2, "en"), (1, "fr")])
        # French subtitles, then forced ones extracted from that same track for the French audio.
        # No English track: no forced ones for the original language, so no default subtitle.
        self.assertEqual(
            [(o.source.number, o.source.language, o.forced_only, o.default) for o in selection.subtitles],
            [(1, "fr", False, False), (1, "fr", True, False)],
        )

    def test_star_wars_episode_v(self) -> None:
        """English original language in 5.1: the only track in its language, it is kept (then mixed down to stereo).
        The commentary is discarded; of the duplicate subtitles, the first one ("Wide Screen") is kept."""
        scan = parse_scan_output((FIXTURES / "scan_star_wars_episode_v.txt").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            config = load_config(Path(tmp) / "absent")
        selection = select_tracks(scan.main_title(), "en", config)
        self.assertEqual([(t.number, t.language) for t in selection.audio], [(1, "en"), (2, "fr")])
        self.assertEqual(
            [(o.source.number, o.source.language, o.forced_only, o.default) for o in selection.subtitles],
            [(3, "fr", False, False), (1, "en", False, False), (1, "en", True, True), (3, "fr", True, False)],
        )

    def test_star_wars_episode_vi(self) -> None:
        """Dedicated forced tracks flagged on the DVD (15 to 18, "Wide Screen" then "Letterbox"):
        the first one of each audio language is kept whole."""
        scan = parse_scan_output((FIXTURES / "scan_star_wars_episode_vi.txt").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            config = load_config(Path(tmp) / "absent")
        selection = select_tracks(scan.main_title(), "en", config)
        self.assertEqual([(t.number, t.language) for t in selection.audio], [(1, "en"), (2, "fr")])
        self.assertEqual(
            [(o.source.number, o.source.language, o.forced_only, o.default) for o in selection.subtitles],
            [(3, "fr", False, False), (1, "en", False, False), (15, "en", False, True), (17, "fr", False, False)],
        )

    def test_deadpool(self) -> None:
        """Four languages in 5.1: English original language then French. Subtitles: the first of each language."""
        scan = parse_scan_output((FIXTURES / "scan_deadpool.txt").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            config = load_config(Path(tmp) / "absent")
        selection = select_tracks(scan.main_title(), "en", config)
        self.assertEqual([(t.number, t.language) for t in selection.audio], [(1, "en"), (2, "fr")])
        self.assertEqual(
            [(o.source.number, o.source.language, o.forced_only, o.default) for o in selection.subtitles],
            [(3, "fr", False, False), (1, "en", False, False), (1, "en", True, True), (3, "fr", True, False)],
        )

    def test_shang_chi(self) -> None:
        """No audio description; the only full English track is for the deaf and hard of hearing: kept;
        forced tracks flagged on the DVD, kept whole."""
        scan = parse_scan_output((FIXTURES / "scan_shang_chi.txt").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            config = load_config(Path(tmp) / "absent")
        selection = select_tracks(scan.main_title(), "en", config)
        self.assertEqual([(t.number, t.language) for t in selection.audio], [(1, "en"), (3, "fr")])
        self.assertEqual(
            [(o.source.number, o.source.language, o.forced_only, o.default) for o in selection.subtitles],
            [(2, "fr", False, False), (1, "en", False, False), (9, "en", False, True), (10, "fr", False, False)],
        )

    def test_title_without_tracks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config = load_config(Path(tmp) / "absent")
        selection = select_tracks(Title(1, 3600, (), ()), "en", config)
        self.assertEqual((selection.audio, selection.subtitles), ((), ()))


if __name__ == "__main__":
    unittest.main()
