"""Tests du choix de la langue d'origine (language.py), selon les cas du brief."""

import unittest

from grinrip.disc.scan import AudioTrack
from grinrip.tracks.language import candidate_languages, original_language


def tracks(*languages: str, commentary: tuple[str, ...] = (), described: tuple[str, ...] = ()) -> tuple[AudioTrack, ...]:
    """Pistes audio simulées ; les langues de `commentary` et `described` sont ajoutées à la fin."""
    result = [AudioTrack(i, lang, 2, False, False, "") for i, lang in enumerate(languages, start=1)]
    result += [AudioTrack(len(result) + 1, lang, 2, True, False, "") for lang in commentary]
    result += [AudioTrack(len(result) + 1, lang, 2, False, True, "") for lang in described]
    return tuple(result)


def vo(audio: tuple[AudioTrack, ...], tmdb: str | None = None) -> str:
    return original_language(audio, tmdb, dub_language="fr", fallback_language="en")


class DeductionTest(unittest.TestCase):
    """Sans TMDb : déduction depuis les pistes du disque."""

    def test_cases_from_the_brief(self) -> None:
        cases = {
            ("fr", "ko"): "ko",
            ("fr", "en", "es"): "es",
            ("fr", "en"): "en",
            ("en", "fr"): "en",
            ("fr",): "fr",
            ("de", "it"): "de",  # aucune des deux langues : la première autre
            ("ja", "ko", "fr"): "ja",  # plusieurs autres : la première dans l'ordre du disque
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
        # Langue de doublage allemande, repli anglais : sur un DVD de/en/fr, le français est la VO.
        audio = tracks("de", "en", "fr")
        self.assertEqual(original_language(audio, None, dub_language="de", fallback_language="en"), "fr")


class TmdbChoiceTest(unittest.TestCase):
    def test_tmdb_language_present_on_disc(self) -> None:
        self.assertEqual(vo(tracks("fr", "en"), tmdb="fr"), "fr")  # film français doublé en anglais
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
