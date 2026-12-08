"""Choix des titres à ripper : le film principal, ou tous les épisodes d'un DVD de série."""

from grinrip.disc.scan import ScanResult, Title

DUPLICATE_TOLERANCE_SECONDS = 2  # même durée à 2 s près : doublon (DVD protégé)
MIN_SHARE_OF_LONGEST = 0.5  # plus court que la moitié du plus long : bonus, pas un épisode


def select_titles(scan: ScanResult, episode_min_minutes: int) -> list[Title]:
    """Renvoie les titres à ripper, dans l'ordre du DVD.

    Au moins deux épisodes plausibles : DVD de série, on les garde tous.
    Sinon : le film principal seul.
    """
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
    """Garde un seul titre par durée ; le film principal est préféré à ses doublons."""
    preferred_first = sorted(titles, key=lambda t: (t.index != main_feature, t.index))
    kept: list[Title] = []
    for title in preferred_first:
        if all(abs(title.duration_seconds - other.duration_seconds) > DUPLICATE_TOLERANCE_SECONDS for other in kept):
            kept.append(title)
    return sorted(kept, key=lambda t: t.index)
