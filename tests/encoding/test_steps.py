"""Tests of the steps of a title (encoding/steps.py): shares of the bar and amounts of work."""

import unittest
from pathlib import Path

from grinrip.disc.ifo import Cell, TitleLayout
from grinrip.disc.scan import AudioTrack, SubtitleTrack, Title
from grinrip.encoding.estimate import ENCODE, READ, Step
from grinrip.encoding.jobs import RipJob
from grinrip.encoding.steps import TitlePlan, forced_languages, plan_title
from grinrip.tracks.selection import TrackSelection
from grinrip.tracks.subtitles import SubtitleOutput

LAYOUT = TitleLayout(vts=1, cells=(Cell(1, 1, 0.0, 0, 999_999),), duration=3600.0, palette=(0,) * 16, height=576,
                     subtitle_streams=(0, 1))
FRENCH = SubtitleTrack(1, "fr", False, False, False, "")


def job(*subtitles: SubtitleOutput) -> RipJob:
    title = Title(1, 3600, (AudioTrack(1, "fr", 2, False, False, ""),), (FRENCH,))
    return RipJob(title=title, original_language="fr", selection=TrackSelection(title.audio, subtitles),
                  output=Path("/films/FILM.mkv"), label="FILM")


class StepsTest(unittest.TestCase):
    def test_search_encoding_and_subtitles(self) -> None:
        plan = plan_title(job(SubtitleOutput(FRENCH), SubtitleOutput(FRENCH, forced=True, forced_only=True)),
                          LAYOUT, None)
        self.assertEqual(plan.steps, [Step(READ, 2048 * 1_000_000), Step(ENCODE, 3600), Step(READ, 2048 * 1_000_000)])
        self.assertEqual(plan.shares, [0.1, 0.8, 0.1])
        self.assertEqual((plan.encode_step, plan.subtitle_step), (1, 2))
        self.assertAlmostEqual(plan.title_fraction(1, 0.5), 0.5)

    def test_without_subtitles_the_encoding_is_everything(self) -> None:
        plan = plan_title(job(), LAYOUT, None)
        self.assertEqual(plan.steps, [Step(ENCODE, 3600)])
        self.assertEqual(plan.shares, [1.0])

    def test_excerpt_cuts_the_amounts(self) -> None:
        plan = plan_title(job(SubtitleOutput(FRENCH)), LAYOUT, 360)
        self.assertEqual(plan.steps, [Step(ENCODE, 360), Step(READ, 204_800_000)])

    def test_fraction_is_bounded(self) -> None:
        plan = TitlePlan(searches=0, subtitles=False, read_bytes=0, encode_seconds=10)
        self.assertEqual(plan.title_fraction(0, 1.5), 1.0)

    def test_only_forced_outputs_without_a_flagged_track_are_searched(self) -> None:
        flagged = SubtitleTrack(17, "fr", False, True, False, "")
        selection = TrackSelection((), (SubtitleOutput(FRENCH), SubtitleOutput(flagged, forced=True),
                                        SubtitleOutput(FRENCH, forced=True, forced_only=True)))
        self.assertEqual(forced_languages(selection), ["fr"])


if __name__ == "__main__":
    unittest.main()
