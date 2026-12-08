"""Tests du choix des titres à ripper (titles.py)."""

import unittest
from pathlib import Path

from grinrip.scan import ScanResult, Title, parse_scan_output
from grinrip.titles import is_series, select_titles

FIXTURES = Path(__file__).parent / "fixtures"
EPISODE_MIN = 20


def disc(minutes: list[float], main_feature: int | None = 1) -> ScanResult:
    """DVD simulé : un titre par durée (en minutes), numérotés à partir de 1."""
    titles = tuple(Title(index, round(length * 60), (), ()) for index, length in enumerate(minutes, start=1))
    return ScanResult(titles=titles, main_feature=main_feature)


def selected_indexes(scan: ScanResult) -> list[int]:
    return [title.index for title in select_titles(scan, EPISODE_MIN)]


class SelectTitlesTest(unittest.TestCase):
    def test_film_with_short_bonuses(self) -> None:
        self.assertEqual(selected_indexes(disc([1, 105, 8, 12], main_feature=2)), [2])

    def test_film_with_long_making_of(self) -> None:
        # 25 min, c'est moins de la moitié du film : bonus, pas épisode.
        self.assertEqual(selected_indexes(disc([105, 25], main_feature=1)), [1])

    def test_series(self) -> None:
        self.assertEqual(selected_indexes(disc([1, 44, 42, 45, 3], main_feature=2)), [2, 3, 4])

    def test_fake_titles_of_a_protected_dvd(self) -> None:
        # Le même film répété (à quelques dixièmes de seconde près) : un seul titre.
        self.assertEqual(selected_indexes(disc([105, 105.01, 105.02, 105, 2], main_feature=3)), [3])

    def test_series_with_duplicated_episodes(self) -> None:
        self.assertEqual(selected_indexes(disc([44, 44, 42, 42], main_feature=1)), [1, 3])

    def test_short_episodes_below_threshold(self) -> None:
        # Dessins animés de 12 min : en dessous du seuil, seul le titre principal est pris.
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

    def test_real_film_among_many_short_titles(self) -> None:
        scan = parse_scan_output((FIXTURES / "scan_deadpool.txt").read_text(encoding="utf-8"))
        self.assertEqual([t.index for t in select_titles(scan, EPISODE_MIN)], [23])


if __name__ == "__main__":
    unittest.main()
