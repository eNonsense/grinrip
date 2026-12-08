"""Tests de la lecture de l'avancement d'une copie dans /proc (read_progress.py)."""

import os
import tempfile
import unittest
from pathlib import Path

from grinrip.delivery.read_progress import read_fraction


class ReadFractionTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.film = Path(self._tmp.name) / "film.mkv"
        self.film.write_bytes(b"x" * 1000)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_position_of_a_file_opened_by_this_process(self) -> None:
        """Vrai /proc : ce processus ouvre le fichier et en lit le quart."""
        with self.film.open("rb", buffering=0) as film:
            film.read(250)
            self.assertEqual(read_fraction(os.getpid(), self.film), 0.25)
        self.assertIsNone(read_fraction(os.getpid(), self.film))  # fichier refermé

    def test_unknown_process(self) -> None:
        self.assertIsNone(read_fraction(999_999_999, self.film))

    def test_fake_proc(self) -> None:
        proc = Path(self._tmp.name) / "proc"
        (proc / "42" / "fd").mkdir(parents=True)
        (proc / "42" / "fdinfo").mkdir()
        (proc / "42" / "fd" / "5").symlink_to(self.film)
        (proc / "42" / "fdinfo" / "5").write_text("pos:\t600\nflags:\t0100000\n")
        self.assertEqual(read_fraction(42, self.film, proc), 0.6)


if __name__ == "__main__":
    unittest.main()
