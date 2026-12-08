"""Tests of the choice of the original language (language.py), following the cases of the brief."""

import unittest

from grinrip.disc.scan import AudioTrack
from grinrip.tracks.language import candidate_languages, original_language


def tracks(*languages: str, commentary: tuple[str, ...] = (), described: tuple[str, ...] = ()) -> tuple[AudioTrack, ...]:
    """Simulated audio tracks; the languages of `commentary` and `described` are added at the end."""
    result = [AudioTrack(i, lang, 2, False, False, "") for i, lang in enumerate(languages, start=1)]
    result += [AudioTrack(len(result) + 1, lang, 2, True, False, "") for lang in commentary]
    result += [AudioTrack(len(result) + 1, lang, 2, False, True, "") for lang in described]
    return tuple(result)


def vo(audio: tuple[AudioTrack, ...], tmdb: str | None = None) -> str:
    return original_language(audio, tmdb, dub_language="fr", fallback_language="en")


class DeductionTest(unittest.TestCase):
    """Without TMDb: deduction from the tracks of the disc."""

    def test_cases_from_the_brief(self) -> None:
        cases = {
            ("fr", "ko"): "ko",
            ("fr", "en", "es"): "es",
            ("fr", "en"): "en",
            ("en", "fr"): "en",
            ("fr",): "fr",
            ("de", "it"): "de",  # neither of the two languages: the first other one
            ("ja", "ko", "fr"): "ja",  # several other ones: the first in disc order
        }
        for languages, expected in cases.items():
            with self.subTest(languages=languages):
                self.assertEqual(vo(tracks(*languages)), expected)

    def test_commentary_and_audio_description_are_ignored(self) -> None:
        self.assertEqual(vo(tracks("fr", "en", commentary=("es",))), "en")
        self.assertEqual(vo(tracks("fr", described=("de",))), "fr")

    def test_undetermined_language(self) -> None:
        self.assertEqual(vo(tracks("und", "fr")), "fr")
        self.assertEqual(vo(tracks("und")), "und")
        self.assertEqual(vo(()), "und")

    def test_configured_languages(self) -> None:
        # German dubbing language, English fallback: on a de/en/fr DVD, French is the original language.
        audio = tracks("de", "en", "fr")
        self.assertEqual(original_language(audio, None, dub_language="de", fallback_language="en"), "fr")


class TmdbChoiceTest(unittest.TestCase):
    def test_tmdb_language_present_on_disc(self) -> None:
        self.assertEqual(vo(tracks("fr", "en"), tmdb="fr"), "fr")  # French film dubbed in English
        self.assertEqual(vo(tracks("fr", "en", "es"), tmdb="en"), "en")

    def test_tmdb_language_absent_from_disc(self) -> None:
        self.assertEqual(vo(tracks("fr", "ko"), tmdb="zh"), "ko")

    def test_tmdb_language_only_on_a_commentary_track(self) -> None:
        self.assertEqual(vo(tracks("fr", "en", commentary=("es",)), tmdb="es"), "en")


class CandidateLanguagesTest(unittest.TestCase):
    def test_order_without_duplicates(self) -> None:
        self.assertEqual(candidate_languages(tracks("en", "fr", "en", commentary=("de",))), ["en", "fr"])


if __name__ == "__main__":
    unittest.main()
