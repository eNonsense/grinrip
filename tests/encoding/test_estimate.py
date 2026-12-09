"""Tests of the step-by-step remaining time (encoding/estimate.py)."""

import unittest

from grinrip.encoding.estimate import DEFAULT_READ_SPEED, ENCODE, READ, RemainingTime, Step

GB = 1_000_000_000


class RemainingTimeTest(unittest.TestCase):
    def test_unknown_until_the_encoding_is_measured(self) -> None:
        estimate = RemainingTime([Step(READ, GB), Step(ENCODE, 3600)])
        estimate.start(0)
        self.assertIsNone(estimate.remaining(0.0, 0))

    def test_read_at_the_default_speed_then_measured(self) -> None:
        estimate = RemainingTime([Step(READ, 9 * GB)])
        estimate.start(0)
        self.assertAlmostEqual(estimate.remaining(0.0, 0), 9 * GB / DEFAULT_READ_SPEED)
        self.assertAlmostEqual(estimate.remaining(0.1, 5), 0.9 * 9 * GB / DEFAULT_READ_SPEED)  # too early to measure
        # 10 % in 300 s: 3 MB/s, the 90 % left take 2700 s.
        self.assertAlmostEqual(estimate.remaining(0.1, 300), 2700)

    def test_each_speed_applies_to_the_steps_of_its_kind(self) -> None:
        estimate = RemainingTime([Step(READ, GB), Step(ENCODE, 3600), Step(READ, GB)])
        estimate.start(1)
        estimate.remaining(0.0, 100)
        # 1800 film seconds in 600 s: 3× real time; reading at the default speed.
        seconds = estimate.remaining(0.5, 700)
        self.assertAlmostEqual(seconds, 600 + GB / DEFAULT_READ_SPEED)

    def test_new_step_measures_from_its_own_start(self) -> None:
        estimate = RemainingTime([Step(ENCODE, 100), Step(ENCODE, 100)])
        estimate.start(0)
        estimate.remaining(0.0, 0)
        estimate.remaining(1.0, 100)  # 1 film second per second
        estimate.start(1)
        self.assertAlmostEqual(estimate.remaining(0.0, 500), 100)  # not measured over the gap between the steps


if __name__ == "__main__":
    unittest.main()
