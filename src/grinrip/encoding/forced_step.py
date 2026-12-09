"""Step of the forced subtitle search of a title: one HandBrake search per audio language to search."""

import logging
from dataclasses import replace
from pathlib import Path

from grinrip.encoding.forced_search import search_command
from grinrip.encoding.jobs import RipJob
from grinrip.encoding.steps import forced_languages
from grinrip.encoding.title_progress import TitleProgress
from grinrip.i18n import _
from grinrip.services import HandBrake
from grinrip.tracks.langcodes import language_name
from grinrip.tracks.selection import TrackSelection
from grinrip.tracks.subtitles import ForcedTrack, apply_forced_search, needs_search

logger = logging.getLogger("grinrip")


def find_forced_subtitles(mount_point: Path, job: RipJob, preset_options: list[str], excerpt_seconds: int | None,
                          log_dir: Path, progress: TitleProgress, handbrake: HandBrake) -> TrackSelection:
    """Search for the forced subtitles of each audio language kept; return the tracks to keep.

    The searches are the first steps of the title (steps.py), one per language.
    """
    for output in job.selection.subtitles:
        if output.forced and not needs_search(output):
            logger.info("Forced subtitles (%s): DVD track %d (flagged as forced on the DVD, kept whole)",
                        output.source.language, output.source.number)
    found: dict[str, ForcedTrack | None] = {}
    for step, language in enumerate(forced_languages(job.selection)):
        audio = next(track for track in job.selection.audio if track.language == language)
        output = log_dir / "forced_subtitle_search.mkv"
        command = search_command(mount_point, job.title.index, audio.number, preset_options, output, excerpt_seconds)

        def on_search(percent: float, step: int = step, language: str = language) -> bool:
            text = _("{label}: searching for forced subtitles ({language}), {percent}%").format(
                label=job.label, language=language_name(language), percent=f"{percent:.0f}")
            return progress.show(step, percent / 100, text)

        found[language] = handbrake.search_forced(command, output, log_dir / "handbrake.log", on_search)
        logger.info("Forced subtitles (%s): %s", language, describe_forced(found[language]))
    subtitles = apply_forced_search(list(job.selection.subtitles), job.title.subtitles, found)
    return replace(job.selection, subtitles=tuple(subtitles))


def describe_forced(track: ForcedTrack | None) -> str:
    if track is None:
        return "none, no forced track"
    kind = "images flagged as forced" if track.flagged_only else "dedicated track, kept whole"
    return f"DVD track {track.number} ({kind})"
