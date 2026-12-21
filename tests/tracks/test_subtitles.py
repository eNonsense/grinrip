"""Tests of the subtitle selection (subtitles.py), including forced subtitles."""

import unittest

from grinrip.disc.scan import SubtitleTrack
from grinrip.tracks.subtitles import (ForcedTrack, SubtitleOutput, apply_forced_search, forced_source,
                                      needs_search, select_subtitles)


def s(number: int, language: str, sdh: bool = False, forced: bool = False, commentary: bool = False) -> SubtitleTrack:
    return SubtitleTrack(number, language, sdh, forced, commentary, "")


def outputs(subtitles: tuple[SubtitleTrack, ...], audio: list[str], sdh: bool = True, forced: bool = True) -> list[tuple]:
    """(track number, forced only, default) for each output track."""
    return [(o.source.number, o.forced_only, o.default)
            for o in select_subtitles(subtitles, ("fr", "en"), sdh, forced, audio)]


class NormalSubtitlesTest(unittest.TestCase):
    def test_order_normal_then_hearing_impaired(self) -> None:
        subtitles = (s(1, "en", sdh=True), s(2, "en"), s(3, "de"), s(4, "fr", sdh=True), s(5, "fr"))
        self.assertEqual(outputs(subtitles, [], forced=False),
                         [(5, False, False), (2, False, False), (4, False, False), (1, False, False)])

    def test_hearing_impaired_disabled(self) -> None:
        self.assertEqual(outputs((s(1, "fr"), s(2, "fr", sdh=True)), [], sdh=False, forced=False), [(1, False, False)])

    def test_commentary_and_other_languages_excluded(self) -> None:
        subtitles = (s(1, "fr", commentary=True), s(2, "fr"), s(3, "es"), s(4, "und"))
        self.assertEqual(outputs(subtitles, [], forced=False), [(2, False, False)])

    def test_one_track_per_language_and_kind(self) -> None:
        self.assertEqual(outputs((s(1, "fr"), s(2, "fr"), s(3, "en")), [], forced=False),
                         [(1, False, False), (3, False, False)])

    def test_undetermined_track_kept_when_no_wanted_language(self) -> None:
        # Mean Streets: a single track, with no language declared on the DVD.
        subtitles = (s(1, "und", commentary=True), s(2, "es"), s(3, "und"), s(4, "und"))
        self.assertEqual(outputs(subtitles, ["en", "fr"]), [(3, False, False)])

    def test_undetermined_track_dropped_when_a_wanted_language_exists(self) -> None:
        self.assertEqual(outputs((s(1, "und"), s(2, "en", sdh=True)), [], forced=False), [(2, False, False)])


class ForcedSubtitlesTest(unittest.TestCase):
    def test_one_forced_track_per_audio_language_vo_by_default(self) -> None:
        # Korean film: audio ko (original language) then fr; subtitles ko, fr, en on the disc.
        subtitles = (s(1, "ko"), s(2, "fr"), s(3, "en"))
        self.assertEqual(outputs(subtitles, ["ko", "fr"]), [
            (2, False, False), (3, False, False),  # normal ones: fr, en
            (1, True, True),  # forced ones of the original language, shown automatically with the default audio
            (2, True, False),  # French forced ones, for listening in French
        ])

    def test_audio_language_without_subtitles(self) -> None:
        self.assertEqual(outputs((s(1, "fr"),), ["en", "fr"]), [(1, False, False), (1, True, False)])

    def test_flagged_dedicated_track_is_preferred_and_kept_whole(self) -> None:
        """Star Wars VI: the track is flagged as forced, not its images: filtering them would empty it."""
        subtitles = (s(1, "en"), s(2, "en", forced=True))
        self.assertEqual(outputs(subtitles, ["en"]), [(1, False, False), (2, False, True)])

    def test_only_assumed_tracks_need_a_search(self) -> None:
        self.assertTrue(needs_search(SubtitleOutput(s(1, "en"), forced=True, forced_only=True)))
        self.assertFalse(needs_search(SubtitleOutput(s(2, "en", forced=True), forced=True)))
        self.assertFalse(needs_search(SubtitleOutput(s(1, "en"))))

    def test_forced_disabled(self) -> None:
        self.assertEqual(outputs((s(1, "en"),), ["en"], forced=False), [(1, False, False)])

    def test_forced_source(self) -> None:
        self.assertEqual(forced_source([s(1, "fr", sdh=True), s(2, "fr")], "fr").number, 2)
        self.assertEqual(forced_source([s(1, "fr", sdh=True)], "fr").number, 1)
        self.assertIsNone(forced_source([s(1, "fr")], "ko"))


class ForcedSearchTest(unittest.TestCase):
    """Deadpool: track 1 (full English), 3 (full French), 15 and 17 (dedicated forced ones, not flagged)."""

    def setUp(self) -> None:
        self.subtitles = (s(1, "en"), s(3, "fr"), s(15, "en"), s(17, "fr"))
        self.planned = select_subtitles(self.subtitles, ("fr", "en"), False, True, ["en", "fr"])

    def result(self, found: dict) -> list[tuple]:
        return [(o.source.number, o.forced, o.forced_only, o.default)
                for o in apply_forced_search(self.planned, self.subtitles, found)]

    def test_dedicated_tracks_replace_the_planned_ones(self) -> None:
        found = {"en": ForcedTrack(15, flagged_only=False), "fr": ForcedTrack(17, flagged_only=False)}
        self.assertEqual(self.result(found), [(3, False, False, False), (1, False, False, False),
                                              (15, True, False, True), (17, True, False, False)])

    def test_flagged_images_of_the_full_track(self) -> None:
        self.assertEqual(self.result({"en": ForcedTrack(1, flagged_only=True)})[2], (1, True, True, True))

    def test_nothing_found_removes_the_forced_track(self) -> None:
        self.assertEqual(self.result({"en": None, "fr": ForcedTrack(17, False)}),
                         [(3, False, False, False), (1, False, False, False), (17, True, False, False)])

    def test_track_flagged_on_the_dvd_is_not_replaced(self) -> None:
        """Star Wars VI: HandBrake picks the full French track (a single flagged image) over track 17."""
        subtitles = (s(1, "en"), s(3, "fr"), s(15, "en", forced=True), s(17, "fr", forced=True))
        planned = select_subtitles(subtitles, ("fr", "en"), False, True, ["en", "fr"])
        result = apply_forced_search(planned, subtitles, {"fr": ForcedTrack(3, flagged_only=True)})
        self.assertEqual(result, planned)

    def test_dedicated_track_taken_as_the_full_one_is_replaced(self) -> None:
        """Le Sel de la Terre: tracks 1 and 2 in French, both "Wide Screen"; the search finds track 1
        (translation of the passages in Portuguese only): the full track becomes track 2."""
        subtitles = (SubtitleTrack(1, "fr", False, False, False, "Francais (Wide Screen) [VOBSUB]"),
                     SubtitleTrack(2, "fr", False, False, False, "Francais (Wide Screen) [VOBSUB]"))
        planned = select_subtitles(subtitles, ("fr",), False, True, ["fr"])
        result = apply_forced_search(planned, subtitles, {"fr": ForcedTrack(1, flagged_only=False)})
        self.assertEqual([(o.source.number, o.forced, o.forced_only, o.default) for o in result],
                         [(2, False, False, False), (1, True, False, True)])

    def test_same_track_in_another_format_is_not_the_full_one(self) -> None:
        """Track 2 is track 1 in Letterbox: the same subtitles; without another full track, none is kept."""
        subtitles = (SubtitleTrack(1, "fr", False, False, False, "Francais (Wide Screen) [VOBSUB]"),
                     SubtitleTrack(2, "fr", False, False, False, "Francais (Letterbox) [VOBSUB]"))
        planned = select_subtitles(subtitles, ("fr",), False, True, ["fr"])
        result = apply_forced_search(planned, subtitles, {"fr": ForcedTrack(1, flagged_only=False)})
        self.assertEqual([(o.source.number, o.forced) for o in result], [(1, True)])

    def test_flagged_images_keep_the_full_track(self) -> None:
        """Forced images flagged in the full track: the same source twice is right (all images, forced ones)."""
        result = apply_forced_search(self.planned, self.subtitles, {"fr": ForcedTrack(3, flagged_only=True)})
        self.assertEqual([(o.source.number, o.forced, o.forced_only) for o in result][0], (3, False, False))

    def test_language_not_searched_keeps_the_planned_track(self) -> None:
        self.assertEqual(self.result({}), [(o.source.number, o.forced, o.forced_only, o.default) for o in self.planned])


if __name__ == "__main__":
    unittest.main()
