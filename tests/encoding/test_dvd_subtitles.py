"""Tests of the subtitle tracks written from the units of the DVD (encoding/dvd_subtitles.py)."""

import tempfile
import unittest
from pathlib import Path

from grinrip.disc.ifo import Cell, TitleLayout
from grinrip.disc.scan import SubtitleTrack
from grinrip.disc.vob_subtitles import SubtitleUnit
from grinrip.encoding.dvd_subtitles import subtitle_name, wanted_streams, write_subtitle_files
from grinrip.tracks.selection import TrackSelection
from grinrip.tracks.subtitles import SubtitleOutput
from tests.disc.test_spu import EMPTY
from tests.fakes import subtitle_unit

LAYOUT = TitleLayout(vts=1, cells=(Cell(1, 1, 0.0, 0, 9),), duration=60.0, palette=(0,) * 16, height=576,
                     subtitle_streams=(0, 1, 0x10))
FRENCH = SubtitleTrack(1, "fr", False, False, False, "")
ENGLISH_SDH = SubtitleTrack(2, "en", True, False, False, "")
FLAGGED = SubtitleTrack(3, "fr", False, True, False, "")


class DvdSubtitlesTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self._tmp.name) / "subtitles"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_streams_of_the_kept_tracks(self) -> None:
        selection = TrackSelection((), (SubtitleOutput(FLAGGED, forced=True), SubtitleOutput(FRENCH),
                                        SubtitleOutput(SubtitleTrack(9, "de", False, False, False, ""))))
        self.assertEqual(wanted_streams(selection, LAYOUT), {0x10, 0})  # track 9: not in the IFO

    def test_files_and_flags(self) -> None:
        units = {0: [SubtitleUnit(1.0, EMPTY), SubtitleUnit(2.0, subtitle_unit()),
                     SubtitleUnit(3.0, subtitle_unit(forced=True))],
                 1: [SubtitleUnit(1.0, EMPTY)]}
        selection = TrackSelection((), (
            SubtitleOutput(FRENCH),
            SubtitleOutput(ENGLISH_SDH),  # only empty units: not added
            SubtitleOutput(FRENCH, forced=True, forced_only=True, default=True),
        ))
        files = write_subtitle_files(selection, LAYOUT, units, self.folder)
        self.assertEqual([(f.idx.name, f.name, f.language, f.default, f.forced) for f in files], [
            ("subtitles_1.idx", "French", "fr", False, False),
            ("subtitles_3.idx", "French (forced)", "fr", True, True),
        ])
        self.assertEqual(files[0].idx.read_text().count("timestamp:"), 2)  # the empty unit is skipped
        self.assertEqual(files[1].idx.read_text().count("timestamp:"), 1)  # only the forced image
        self.assertTrue(files[1].idx.with_suffix(".sub").exists())

    def test_names(self) -> None:
        self.assertEqual(subtitle_name(SubtitleOutput(ENGLISH_SDH)), "English (SDH)")
        self.assertEqual(subtitle_name(SubtitleOutput(FLAGGED, forced=True)), "French (forced)")


if __name__ == "__main__":
    unittest.main()
