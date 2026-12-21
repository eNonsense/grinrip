"""Tests of the language codes and names (langcodes.py)."""

import unittest

from grinrip.tracks.langcodes import language_name, to_two_letter


class TwoLetterTest(unittest.TestCase):
    def test_both_variants_of_iso_639_2(self) -> None:
        self.assertEqual([to_two_letter(code) for code in ("fra", "fre", "ENG", "fr")], ["fr", "fr", "en", "fr"])

    def test_undetermined(self) -> None:
        self.assertEqual([to_two_letter(code) for code in ("", "und", " UND ")], ["und", "und", "und"])

    def test_unknown_code_kept(self) -> None:
        self.assertEqual(to_two_letter("Xyz"), "xyz")


class LanguageNameTest(unittest.TestCase):
    def test_known_language(self) -> None:
        self.assertEqual(language_name("ko"), "Korean")

    def test_undetermined_language(self) -> None:
        self.assertEqual(language_name("und"), "Unknown language")

    def test_language_without_a_name(self) -> None:
        self.assertEqual(language_name("xyz"), "xyz")
