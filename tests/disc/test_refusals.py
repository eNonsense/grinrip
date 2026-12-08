"""Tests de la mémoire du dernier « Non » (refusals.py)."""

import tempfile
import unittest
from pathlib import Path

from grinrip.disc.refusals import REFUSAL_WINDOW_SECONDS, recently_refused, refusal_file, remember_refusal


class RefusalTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_same_disc_shortly_after(self) -> None:
        remember_refusal(self.dir, "DEADPOOL", now=1000.0)
        self.assertTrue(recently_refused(self.dir, "DEADPOOL", now=1030.0))

    def test_other_disc(self) -> None:
        remember_refusal(self.dir, "DEADPOOL", now=1000.0)
        self.assertFalse(recently_refused(self.dir, "STAR_WARS", now=1030.0))

    def test_same_disc_later(self) -> None:
        remember_refusal(self.dir, "DEADPOOL", now=1000.0)
        self.assertFalse(recently_refused(self.dir, "DEADPOOL", now=1000.0 + REFUSAL_WINDOW_SECONDS))

    def test_no_refusal_or_unreadable_file(self) -> None:
        self.assertFalse(recently_refused(self.dir, "DEADPOOL"))
        refusal_file(self.dir).write_text("pas du json", encoding="utf-8")
        self.assertFalse(recently_refused(self.dir, "DEADPOOL"))


if __name__ == "__main__":
    unittest.main()
