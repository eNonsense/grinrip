"""Choice of the titles to rip: the main film, or all the episodes of a series DVD."""

from grinrip.disc.scan import ScanResult, Title

DUPLICATE_TOLERANCE_SECONDS = 2  # same duration within 2 s: duplicate (protected DVD)
MIN_SHARE_OF_LONGEST = 0.5  # shorter than half the longest: bonus, not an episode


def select_titles(scan: ScanResult, episode_min_minutes: int, film: bool = False) -> list[Title]:
    """Return the titles to rip, in DVD order.

    `film`: TMDb found a film, not a series: the main film alone, even if long
    extras look like episodes. Otherwise, at least two plausible episodes:
    series DVD, all of them are kept; else the main film alone.
    """
    if film:
        return [scan.main_title()]
    episodes = find_episodes(scan, episode_min_minutes)
    return episodes if len(episodes) >= 2 else [scan.main_title()]


def is_series(selected: list[Title]) -> bool:
    return len(selected) > 1


def find_episodes(scan: ScanResult, episode_min_minutes: int) -> list[Title]:
    long_titles = [t for t in scan.titles if t.duration_seconds >= episode_min_minutes * 60]
    if not long_titles:
        return []
    longest = max(t.duration_seconds for t in long_titles)
    candidates = [t for t in long_titles if t.duration_seconds >= longest * MIN_SHARE_OF_LONGEST]
    return _without_duplicates(candidates, scan.main_feature)


def _without_duplicates(titles: list[Title], main_feature: int | None) -> list[Title]:
    """Keep a single title per duration; the main film is preferred over its duplicates."""
    preferred_first = sorted(titles, key=lambda t: (t.index != main_feature, t.index))
    kept: list[Title] = []
    for title in preferred_first:
        if all(abs(title.duration_seconds - other.duration_seconds) > DUPLICATE_TOLERANCE_SECONDS for other in kept):
            kept.append(title)
    return sorted(kept, key=lambda t: t.index)
