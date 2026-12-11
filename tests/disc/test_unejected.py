"""Tests of the memory of a DVD ripped but not ejected (unejected.py)."""

import tempfile
import unittest
from pathlib import Path

from grinrip.disc.unejected import (UNEJECTED_WINDOW_SECONDS, forget_unejected, remember_unejected,
                                    ripped_and_unejected, unejected_file)


class UnejectedTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_same_disc_remounted_shortly_after(self) -> None:
        remember_unejected(self.dir, "DEADPOOL", now=1000.0)
        self.assertTrue(ripped_and_unejected(self.dir, "DEADPOOL", now=1001.0))

    def test_other_disc(self) -> None:
        remember_unejected(self.dir, "DEADPOOL", now=1000.0)
        self.assertFalse(ripped_and_unejected(self.dir, "STAR_WARS", now=1001.0))

    def test_same_disc_later(self) -> None:
        remember_unejected(self.dir, "DEADPOOL", now=1000.0)
        self.assertFalse(ripped_and_unejected(self.dir, "DEADPOOL", now=1000.0 + UNEJECTED_WINDOW_SECONDS))

    def test_forgotten_when_the_disc_left_the_drive(self) -> None:
        remember_unejected(self.dir, "DEADPOOL", now=1000.0)
        forget_unejected(self.dir)
        self.assertFalse(ripped_and_unejected(self.dir, "DEADPOOL", now=1001.0))
        forget_unejected(self.dir)  # nothing to forget: no error

    def test_no_memory_or_unreadable_file(self) -> None:
        self.assertFalse(ripped_and_unejected(self.dir, "DEADPOOL"))
        unejected_file(self.dir).write_text("not json", encoding="utf-8")
        self.assertFalse(ripped_and_unejected(self.dir, "DEADPOOL"))


if __name__ == "__main__":
    unittest.main()
