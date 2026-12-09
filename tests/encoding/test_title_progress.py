"""Tests of the progress of a title in the shared window (encoding/title_progress.py)."""

import unittest

from grinrip.encoding.estimate import RemainingTime
from grinrip.encoding.steps import TitlePlan
from grinrip.encoding.title_progress import TitleProgress
from tests.fakes import FakeClock, FakeWindow


class TitleProgressTest(unittest.TestCase):
    def setUp(self) -> None:
        # Second title of two: one search (9 GB read), one hour of film, the subtitles.
        self.plan = TitlePlan(searches=1, subtitles=True, read_bytes=9e9, encode_seconds=3600)
        self.window, self.clock = FakeWindow("Encoding"), FakeClock(0)
        estimate = RemainingTime([step for _ in range(2) for step in self.plan.steps])
        self.progress = TitleProgress(self.window, estimate, self.clock, self.plan, first_step=3, done=1, count=2)

    def test_bar_of_the_whole_rip(self) -> None:
        self.progress.show(1, 0.5, "FILM: encoding, 50%")
        self.assertEqual(self.window.updates, [(75.0, "FILM: encoding, 50%")])

    def test_remaining_time_waits_for_the_encoding(self) -> None:
        self.progress.show(0, 0.0, "search")
        self.progress.show(1, 0.0, "encoding")
        self.clock.now = 600
        self.progress.show(1, 0.5, "encoding")  # 1800 film seconds in 600 s
        self.assertEqual(self.window.remaining[:2], ["Time left: calculated as soon as encoding starts",
                                                     "Time left: estimating…"])
        self.assertTrue(self.window.remaining[2].startswith("Time left: "))
        self.assertNotIn("estimating", self.window.remaining[2])

    def test_cancel(self) -> None:
        self.assertTrue(self.progress.show(0, 0.1, "search"))
        self.window.cancelled = True
        self.assertFalse(self.progress.show(0, 0.2, "search"))


if __name__ == "__main__":
    unittest.main()
