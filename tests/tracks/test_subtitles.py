"""Tests de la sélection des sous-titres (subtitles.py), dont les sous-titres forcés."""

import unittest

from grinrip.disc.scan import SubtitleTrack
from grinrip.tracks.subtitles import ForcedTrack, apply_forced_search, forced_source, select_subtitles


def s(number: int, language: str, sdh: bool = False, forced: bool = False, commentary: bool = False) -> SubtitleTrack:
    return SubtitleTrack(number, language, sdh, forced, commentary, "")


def outputs(subtitles: tuple[SubtitleTrack, ...], audio: list[str], sdh: bool = True, forced: bool = True) -> list[tuple]:
    """(n° de piste, forcés uniquement, par défaut) pour chaque piste produite."""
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


class ForcedSubtitlesTest(unittest.TestCase):
    def test_one_forced_track_per_audio_language_vo_by_default(self) -> None:
        # Film coréen : audio ko (VO) puis fr ; sous-titres ko, fr, en sur le disque.
        subtitles = (s(1, "ko"), s(2, "fr"), s(3, "en"))
        self.assertEqual(outputs(subtitles, ["ko", "fr"]), [
            (2, False, False), (3, False, False),  # normaux : fr, en
            (1, True, True),  # forcés de la VO, affichés d'office avec l'audio par défaut
            (2, True, False),  # forcés français, pour l'écoute en français
        ])

    def test_audio_language_without_subtitles(self) -> None:
        self.assertEqual(outputs((s(1, "fr"),), ["en", "fr"]), [(1, False, False), (1, True, False)])

    def test_dedicated_forced_track_is_preferred(self) -> None:
        subtitles = (s(1, "en"), s(2, "en", forced=True))
        self.assertEqual(outputs(subtitles, ["en"]), [(1, False, False), (2, True, True)])

    def test_forced_disabled(self) -> None:
        self.assertEqual(outputs((s(1, "en"),), ["en"], forced=False), [(1, False, False)])

    def test_forced_source(self) -> None:
        self.assertEqual(forced_source([s(1, "fr", sdh=True), s(2, "fr")], "fr").number, 2)
        self.assertEqual(forced_source([s(1, "fr", sdh=True)], "fr").number, 1)
        self.assertIsNone(forced_source([s(1, "fr")], "ko"))


class ForcedSearchTest(unittest.TestCase):
    """Deadpool : piste 1 (anglais complet), 3 (français complet), 15 et 17 (forcés dédiés, non marqués)."""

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

    def test_language_not_searched_keeps_the_planned_track(self) -> None:
        self.assertEqual(self.result({}), [(o.source.number, o.forced, o.forced_only, o.default) for o in self.planned])


if __name__ == "__main__":
    unittest.main()
