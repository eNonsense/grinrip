"""Tests of the DVD scan (disc/scan.py, disc/report.py, tracks/langcodes.py)."""

import json
import time
import unittest
from pathlib import Path

from grinrip.disc.report import describe
from grinrip.disc.scan import ScanError, parse_scan_output, scan_disc
from grinrip.disc.scan_runner import ScanCancelled, never, run_until_cancelled
from grinrip.tracks.langcodes import to_two_letter
from tests import FIXTURES



def handbrake_output(title_set: dict) -> str:
    """Simulated HandBrakeCLI output: noise blocks then the title block."""
    noise = 'Version: {\n "VersionString": "1.7.2"\n}\nProgress: {\n "State": "SCANNING"\n}\n'
    return noise + "JSON Title Set: " + json.dumps(title_set, indent=4) + "\n"


def title(index: int, minutes: int, audio: list | None = None, subtitles: list | None = None) -> dict:
    return {
        "Index": index,
        "Duration": {"Hours": minutes // 60, "Minutes": minutes % 60, "Seconds": 0},
        "AudioList": audio or [],
        "SubtitleList": subtitles or [],
    }


class RealDvdTest(unittest.TestCase):
    """Output recorded on a real DVD: 2 episodes, number 2 being the longest."""

    def setUp(self) -> None:
        output = (FIXTURES / "scan_path_of_the_dragon.txt").read_text(encoding="utf-8")
        self.scan = parse_scan_output(output)
        self.title = self.scan.main_title()

    def test_titles(self) -> None:
        self.assertEqual([(t.index, t.duration_seconds) for t in self.scan.titles], [(1, 2586), (2, 2856)])

    def test_main_feature_is_not_the_longest(self) -> None:
        self.assertEqual(self.title.index, 1)

    def test_tracks(self) -> None:
        self.assertEqual([(a.number, a.language, a.channels) for a in self.title.audio], [(1, "fr", 2), (2, "en", 2)])
        self.assertFalse(any(a.commentary or a.audio_description or a.is_surround for a in self.title.audio))
        self.assertEqual([(s.number, s.language) for s in self.title.subtitles], [(1, "fr")])

    def test_report(self) -> None:
        lines = describe(self.scan, [self.title])
        self.assertEqual(lines[0], "DVD titles (film):")
        self.assertEqual(lines[1], "  No. 1 — 0 h 43 min 06 s [main, to rip]")
        self.assertEqual(lines[2], "  No. 2 — 0 h 47 min 36 s")
        self.assertIn("  2. en — English (AC3, 2.0 ch, 192 kbps)", lines)


class StarWarsDvdTest(unittest.TestCase):
    """Output recorded on a real DVD: film in 5.1, commentary track and subtitles,
    duplicate subtitles ("Wide Screen" and "Letterbox"), small extra titles."""

    def setUp(self) -> None:
        output = (FIXTURES / "scan_star_wars_episode_v.txt").read_text(encoding="utf-8")
        self.scan = parse_scan_output(output)
        self.title = self.scan.main_title()

    def test_titles(self) -> None:
        self.assertEqual(self.title.index, 1)
        self.assertEqual(self.title.duration_seconds, 2 * 3600 + 2 * 60 + 15)
        self.assertEqual([t.index for t in self.scan.titles], [1, 3, 10, 13, 15, 16, 17, 18])

    def test_audio(self) -> None:
        self.assertEqual([(a.number, a.language, a.channels, a.commentary) for a in self.title.audio],
                         [(1, "en", 6, False), (2, "fr", 6, False), (3, "en", 2, True)])

    def test_commentary_subtitles(self) -> None:
        commentary = [s.number for s in self.title.subtitles if s.commentary]
        self.assertEqual(commentary, [9, 10, 11, 12, 13, 14])


class DeadpoolDvdTest(unittest.TestCase):
    """Output recorded on a real DVD: 33 titles, four languages in 5.1, 22 subtitles
    (each language in "Wide Screen" and "Letterbox", then a second series en / fr / de / it)."""

    def setUp(self) -> None:
        self.scan = parse_scan_output((FIXTURES / "scan_deadpool.txt").read_text(encoding="utf-8"))
        self.title = self.scan.main_title()

    def test_titles(self) -> None:
        self.assertEqual(len(self.scan.titles), 33)
        self.assertEqual((self.title.index, self.title.duration_seconds), (23, 6222))

    def test_audio(self) -> None:
        self.assertEqual([(a.language, a.channels, a.commentary) for a in self.title.audio],
                         [("en", 6, False), ("fr", 6, False), ("de", 6, False), ("it", 6, False)])

    def test_subtitles(self) -> None:
        self.assertEqual(len(self.title.subtitles), 22)
        self.assertFalse(any(s.forced or s.hearing_impaired or s.commentary for s in self.title.subtitles))


class ShangChiDvdTest(unittest.TestCase):
    """Output recorded on a real DVD: main title 31, audio description track, English subtitles only
    for the deaf and hard of hearing (Closed Caption), forced tracks flagged on the DVD."""

    def setUp(self) -> None:
        self.scan = parse_scan_output((FIXTURES / "scan_shang_chi.txt").read_text(encoding="utf-8"))
        self.title = self.scan.main_title()

    def test_titles(self) -> None:
        self.assertEqual([t.index for t in self.scan.titles], [31, 32, 33])
        self.assertEqual((self.title.index, self.title.duration_seconds), (31, 2 * 3600 + 6 * 60 + 55))

    def test_audio_description(self) -> None:
        self.assertEqual([(a.number, a.language, a.channels, a.audio_description) for a in self.title.audio],
                         [(1, "en", 6, False), (2, "en", 2, True), (3, "fr", 6, False), (4, "es", 6, False)])

    def test_subtitles(self) -> None:
        self.assertEqual([s.number for s in self.title.subtitles if s.hearing_impaired], [1])
        self.assertEqual([(s.number, s.language) for s in self.title.subtitles if s.forced],
                         [(9, "en"), (10, "fr"), (11, "es")])


class LeSelDeLaTerreDvdTest(unittest.TestCase):
    """Output recorded on a real DVD: French film, 12 titles (extras under 10 min), two French subtitle
    tracks without attribute, the first one only translating the passages in Portuguese."""

    def setUp(self) -> None:
        self.scan = parse_scan_output((FIXTURES / "scan_le_sel_de_la_terre.txt").read_text(encoding="utf-8"))
        self.title = self.scan.main_title()

    def test_titles(self) -> None:
        self.assertEqual(len(self.scan.titles), 12)
        self.assertEqual((self.title.index, self.title.duration_seconds), (2, 3600 + 45 * 60 + 31))

    def test_tracks(self) -> None:
        self.assertEqual([(a.language, a.channels) for a in self.title.audio], [("fr", 6)])
        self.assertEqual([(s.number, s.language, s.forced) for s in self.title.subtitles], [(1, "fr", False), (2, "fr", False)])


class ParseTest(unittest.TestCase):
    def test_attributes(self) -> None:
        audio = [
            {"TrackNumber": 1, "LanguageCode": "kor", "ChannelCount": 6, "Description": "Korean 5.1"},
            {"TrackNumber": 2, "LanguageCode": "eng", "Attributes": {"Commentary": True}},
            {"TrackNumber": 3, "LanguageCode": "fre", "Attributes": {"AltCommentary": True}},
            {"TrackNumber": 4, "LanguageCode": "fra", "Attributes": {"VisuallyImpaired": True}},
        ]
        subtitles = [
            {"TrackNumber": 1, "LanguageCode": "fra", "Attributes": {"ClosedCaption": True}},
            {"TrackNumber": 2, "LanguageCode": "fra", "Attributes": {"Forced": True}},
            {"TrackNumber": 3, "LanguageCode": "und"},
        ]
        scan = parse_scan_output(handbrake_output({"MainFeature": 1, "TitleList": [title(1, 90, audio, subtitles)]}))
        parsed = scan.main_title()
        korean, commentary, alt_commentary, described = parsed.audio
        self.assertEqual((korean.language, korean.is_surround), ("ko", True))
        self.assertTrue(commentary.commentary and alt_commentary.commentary)
        self.assertEqual(alt_commentary.language, "fr")
        self.assertTrue(described.audio_description)
        cc, forced, unknown = parsed.subtitles
        self.assertTrue(cc.hearing_impaired and not cc.forced)
        self.assertTrue(forced.forced and not forced.hearing_impaired)
        self.assertEqual(unknown.language, "und")
        self.assertIn("[SDH]", describe(scan, [parsed])[-3])

    def test_longest_title_without_main_feature(self) -> None:
        output = handbrake_output({"TitleList": [title(1, 5), title(2, 95), title(3, 20)]})
        self.assertEqual(parse_scan_output(output).main_title().index, 2)

    def test_errors(self) -> None:
        for output in ("HandBrake has exited.\n",
                       handbrake_output({"MainFeature": 0, "TitleList": []}),
                       "JSON Title Set: {pas du json"):
            with self.subTest(output=output[:30]), self.assertRaises(ScanError):
                parse_scan_output(output)

    def test_scan_disc_command_and_failure(self) -> None:
        calls: list[list[str]] = []

        def run(args: list[str], cancelled) -> tuple[int, str]:
            calls.append(args)
            return 0, handbrake_output({"MainFeature": 1, "TitleList": [title(1, 90)]})

        scan_disc(Path("/media/dvd"), run=run)
        self.assertEqual(calls[0], ["HandBrakeCLI", "--input", "/media/dvd", "--scan", "--main-feature", "--json"])
        with self.assertRaises(ScanError):
            scan_disc(Path("/media/dvd"), run=lambda args, cancelled: (3, ""))

    def test_scan_stopped_when_cancelled(self) -> None:
        self.assertEqual(run_until_cancelled(["sh", "-c", "echo done"], never), (0, "done\n"))
        started = time.monotonic()
        with self.assertRaises(ScanCancelled):
            run_until_cancelled(["sleep", "30"], lambda: True)
        self.assertLess(time.monotonic() - started, 5)


class LangCodesTest(unittest.TestCase):
    def test_conversion(self) -> None:
        cases = {"fra": "fr", "fre": "fr", "ENG": "en", "ger": "de", "deu": "de", "kor": "ko",
                 "spa": "es", "fr": "fr", "": "und", "und": "und", "xyz": "xyz"}
        for code, expected in cases.items():
            with self.subTest(code=code):
                self.assertEqual(to_two_letter(code), expected)


if __name__ == "__main__":
    unittest.main()
