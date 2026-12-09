"""Tests of the name of the output files (naming.py)."""

import tempfile
import unittest
from pathlib import Path

from grinrip.encoding.naming import base_name, clean_name, output_path, partial_path, proposed_name
from grinrip.tracks.tmdb import TmdbMatch


class NamingTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def touch(self, name: str) -> None:
        (self.dir / name).write_bytes(b"")

    def test_base_name(self) -> None:
        self.assertEqual(base_name("FILM"), "FILM")
        self.assertEqual(base_name("Série (2020)", 1), "Série (2020) - E01")
        self.assertEqual(base_name("SERIE", 12), "SERIE - E12")

    def test_free_name(self) -> None:
        self.assertEqual(output_path(self.dir, "FILM"), self.dir / "FILM.mkv")
        self.assertEqual(output_path(self.dir, "SERIE", 2), self.dir / "SERIE - E02.mkv")

    def test_existing_files_get_a_number(self) -> None:
        self.touch("FILM.mkv")
        self.assertEqual(output_path(self.dir, "FILM"), self.dir / "FILM-2.mkv")
        self.touch("FILM-2.mkv")
        self.assertEqual(output_path(self.dir, "FILM"), self.dir / "FILM-3.mkv")

    def test_existing_episode(self) -> None:
        self.touch("SERIE - E01.mkv")
        self.assertEqual(output_path(self.dir, "SERIE", 1), self.dir / "SERIE - E01-2.mkv")
        self.assertEqual(output_path(self.dir, "SERIE", 2), self.dir / "SERIE - E02.mkv")

    def test_partial_file_counts_as_taken(self) -> None:
        self.touch("FILM.mkv.part")
        self.assertEqual(output_path(self.dir, "FILM"), self.dir / "FILM-2.mkv")

    def test_proposed_name(self) -> None:
        self.assertEqual(proposed_name(TmdbMatch("Affreux, sales et méchants", "it", 1976), "Affreux_DVD"),
                         "Affreux, sales et méchants (1976)")
        self.assertEqual(proposed_name(TmdbMatch("Sans date", "fr"), "DISC"), "Sans date")
        self.assertEqual(proposed_name(TmdbMatch("?", "fr", 2000), "DISC"), "DISC")  # nothing left of the title
        self.assertEqual(proposed_name(None, "Affreux_DVD"), "Affreux_DVD")

    def test_clean_name(self) -> None:
        cases = {
            "Star Wars : Épisode VI - Le Retour du Jedi (1983)": "Star Wars - Épisode VI - Le Retour du Jedi (1983)",
            "Mission: Impossible": "Mission - Impossible",
            "AC/DC \\ Live | 1991": "AC-DC - Live - 1991",
            'Qui a peur ? "Personne" <*>': "Qui a peur Personne",
            "  Fin.  ": "Fin",
            "Tab\tà\nla ligne": "Tab à la ligne",
            " .. ": "",
        }
        for name, expected in cases.items():
            with self.subTest(name=name):
                self.assertEqual(clean_name(name), expected)
        self.assertEqual(len(clean_name("x" * 300)), 200)

    def test_partial_path(self) -> None:
        self.assertEqual(partial_path(self.dir / "FILM-2.mkv"), self.dir / "FILM-2.mkv.part")


if __name__ == "__main__":
    unittest.main()
