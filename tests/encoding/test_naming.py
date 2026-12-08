"""Tests of the name of the output files (naming.py)."""

import tempfile
import unittest
from pathlib import Path

from grinrip.encoding.naming import base_name, output_path, partial_path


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
        self.assertEqual(base_name("SERIE", 1), "SERIE_E01")
        self.assertEqual(base_name("SERIE", 12), "SERIE_E12")

    def test_free_name(self) -> None:
        self.assertEqual(output_path(self.dir, "FILM"), self.dir / "FILM.mkv")
        self.assertEqual(output_path(self.dir, "SERIE", 2), self.dir / "SERIE_E02.mkv")

    def test_existing_files_get_a_number(self) -> None:
        self.touch("FILM.mkv")
        self.assertEqual(output_path(self.dir, "FILM"), self.dir / "FILM-2.mkv")
        self.touch("FILM-2.mkv")
        self.assertEqual(output_path(self.dir, "FILM"), self.dir / "FILM-3.mkv")

    def test_existing_episode(self) -> None:
        self.touch("SERIE_E01.mkv")
        self.assertEqual(output_path(self.dir, "SERIE", 1), self.dir / "SERIE_E01-2.mkv")
        self.assertEqual(output_path(self.dir, "SERIE", 2), self.dir / "SERIE_E02.mkv")

    def test_partial_file_counts_as_taken(self) -> None:
        self.touch("FILM.mkv.part")
        self.assertEqual(output_path(self.dir, "FILM"), self.dir / "FILM-2.mkv")

    def test_partial_path(self) -> None:
        self.assertEqual(partial_path(self.dir / "FILM-2.mkv"), self.dir / "FILM-2.mkv.part")


if __name__ == "__main__":
    unittest.main()
