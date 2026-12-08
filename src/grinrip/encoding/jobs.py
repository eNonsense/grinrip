"""Préparation des encodages : pour chaque titre choisi, pistes et fichier de sortie."""

from dataclasses import dataclass
from pathlib import Path

from grinrip.config.settings import Config
from grinrip.disc.scan import Title
from grinrip.encoding.naming import output_path
from grinrip.tracks.language import original_language
from grinrip.tracks.selection import TrackSelection, select_tracks


@dataclass(frozen=True)
class RipJob:
    title: Title
    original_language: str
    selection: TrackSelection
    output: Path
    label: str  # « PATH_OF_THE_DRAGON » ou « PATH_OF_THE_DRAGON, épisode 2/3 »


def plan_jobs(titles: list[Title], disc_name: str, tmdb_language: str | None, config: Config) -> list[RipJob]:
    """Un encodage par titre ; les épisodes d'un DVD de série sont numérotés à partir de 1."""
    series = len(titles) > 1
    jobs = []
    for number, title in enumerate(titles, start=1):
        language = original_language(title.audio, tmdb_language, config.dub_language, config.fallback_language)
        jobs.append(RipJob(
            title=title,
            original_language=language,
            selection=select_tracks(title, language, config),
            output=output_path(config.destination, disc_name, number if series else None),
            label=f"{disc_name}, épisode {number}/{len(titles)}" if series else disc_name,
        ))
    return jobs


def describe_job(job: RipJob) -> str:
    """Résumé d'un encodage pour le journal."""
    audio = ", ".join(f"{t.number}:{t.language}" for t in job.selection.audio) or "aucune"
    subtitles = ", ".join(
        f"{o.source.number}:{o.source.language}" + (" forcés" if o.forced else "") + (" (marqués)" if o.forced_only else "") + (" défaut" if o.default else "")
        for o in job.selection.subtitles
    ) or "aucun"
    return (f"{job.label} : titre {job.title.index}, VO {job.original_language}, "
            f"audio [{audio}], sous-titres [{subtitles}] → {job.output}")
