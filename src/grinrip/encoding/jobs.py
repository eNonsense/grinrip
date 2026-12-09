"""Preparation of the encodings: for each chosen title, tracks and output file."""

from dataclasses import dataclass
from pathlib import Path

from grinrip.config.settings import Config
from grinrip.disc.scan import Title
from grinrip.encoding.naming import output_path
from grinrip.i18n import _
from grinrip.tracks.language import original_language
from grinrip.tracks.selection import TrackSelection, select_tracks


@dataclass(frozen=True)
class RipJob:
    title: Title
    original_language: str
    selection: TrackSelection
    output: Path
    label: str  # "Shang-Chi (2021)" or "Path of the Dragon (2009), episode 2/3", in the user's language


def plan_jobs(titles: list[Title], film_name: str, tmdb_language: str | None, config: Config) -> list[RipJob]:
    """One encoding per title; the episodes of a series DVD are numbered from 1."""
    series = len(titles) > 1
    jobs = []
    for number, title in enumerate(titles, start=1):
        language = original_language(title.audio, tmdb_language, config.dub_language, config.fallback_language)
        jobs.append(RipJob(
            title=title,
            original_language=language,
            selection=select_tracks(title, language, config),
            output=output_path(config.destination, film_name, number if series else None),
            label=_("{name}, episode {number}/{count}").format(name=film_name, number=number, count=len(titles))
            if series else film_name,
        ))
    return jobs


def describe_job(job: RipJob) -> str:
    """Summary of an encoding for the log."""
    audio = ", ".join(f"{t.number}:{t.language}" for t in job.selection.audio) or "none"
    subtitles = ", ".join(
        f"{o.source.number}:{o.source.language}" + (" forced" if o.forced else "") + (" (flagged)" if o.forced_only else "") + (" default" if o.default else "")
        for o in job.selection.subtitles
    ) or "none"
    return (f"{job.label}: title {job.title.index}, original language {job.original_language}, "
            f"audio [{audio}], subtitles [{subtitles}] → {job.output}")
