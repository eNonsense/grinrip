"""Tests of the choice of titles to rip (titles.py)."""

import unittest

from grinrip.disc.scan import ScanResult, Title, parse_scan_output
from grinrip.disc.titles import is_series, select_titles
from tests import FIXTURES

EPISODE_MIN = 20


def disc(minutes: list[float], main_feature: int | None = 1) -> ScanResult:
    """Simulated DVD: one title per duration (in minutes), numbered from 1."""
    titles = tuple(Title(index, round(length * 60), (), ()) for index, length in enumerate(minutes, start=1))
    return ScanResult(titles=titles, main_feature=main_feature)


def selected_indexes(scan: ScanResult) -> list[int]:
    return [title.index for title in select_titles(scan, EPISODE_MIN)]


class SelectTitlesTest(unittest.TestCase):
    def test_film_with_short_bonuses(self) -> None:
        self.assertEqual(selected_indexes(disc([1, 105, 8, 12], main_feature=2)), [2])

    def test_film_with_long_making_of(self) -> None:
        # 25 min is less than half the film: bonus, not an episode.
        self.assertEqual(selected_indexes(disc([105, 25], main_feature=1)), [1])

    def test_film_on_tmdb_with_long_extras(self) -> None:
        """Extras longer than half the film look like episodes; TMDb knows a film: the main title alone."""
        scan = disc([95, 60, 55, 3], main_feature=1)
        self.assertEqual(selected_indexes(scan), [1, 2, 3])  # without TMDb: taken for a series
        self.assertEqual([t.index for t in select_titles(scan, EPISODE_MIN, film=True)], [1])

    def test_series(self) -> None:
        self.assertEqual(selected_indexes(disc([1, 44, 42, 45, 3], main_feature=2)), [2, 3, 4])

    def test_fake_titles_of_a_protected_dvd(self) -> None:
        # The same film repeated (within a few tenths of a second): a single title.
        self.assertEqual(selected_indexes(disc([105, 105.01, 105.02, 105, 2], main_feature=3)), [3])

    def test_series_with_duplicated_episodes(self) -> None:
        self.assertEqual(selected_indexes(disc([44, 44, 42, 42], main_feature=1)), [1, 3])

    def test_short_episodes_below_threshold(self) -> None:
        # 12 min cartoons: below the threshold, only the main title is taken.
        self.assertEqual(selected_indexes(disc([12, 13, 12.5], main_feature=1)), [1])

    def test_no_main_feature_falls_back_to_longest(self) -> None:
        self.assertEqual(selected_indexes(disc([10, 95, 15], main_feature=None)), [2])

    def test_threshold_is_configurable(self) -> None:
        scan = disc([12, 13, 12.5], main_feature=1)
        self.assertEqual([t.index for t in select_titles(scan, 10)], [1, 2, 3])

    def test_real_series_dvd(self) -> None:
        scan = parse_scan_output((FIXTURES / "scan_path_of_the_dragon.txt").read_text(encoding="utf-8"))
        selected = select_titles(scan, EPISODE_MIN)
        self.assertEqual([t.index for t in selected], [1, 2])
        self.assertTrue(is_series(selected))
        self.assertFalse(is_series(select_titles(disc([105]), EPISODE_MIN)))

    def test_real_film_with_short_extras(self) -> None:
        scan = parse_scan_output((FIXTURES / "scan_star_wars_episode_v.txt").read_text(encoding="utf-8"))
        selected = select_titles(scan, EPISODE_MIN)
        self.assertEqual([t.index for t in selected], [1])
        self.assertFalse(is_series(selected))

    def test_real_film_with_a_long_documentary(self) -> None:
        """Easy Rider: the film (1 h 31) and a documentary of 1 h 05, more than half of it."""
        scan = parse_scan_output((FIXTURES / "scan_easy_rider.txt").read_text(encoding="utf-8"))
        self.assertEqual([t.index for t in select_titles(scan, EPISODE_MIN)], [1, 2])  # without TMDb
        self.assertEqual([t.index for t in select_titles(scan, EPISODE_MIN, film=True)], [1])

    def test_real_film_among_many_short_titles(self) -> None:
        scan = parse_scan_output((FIXTURES / "scan_deadpool.txt").read_text(encoding="utf-8"))
        self.assertEqual([t.index for t in select_titles(scan, EPISODE_MIN)], [23])


if __name__ == "__main__":
    unittest.main()
