"""Encoding of all the chosen titles, in a single progress window.

For each title: search for the forced subtitles of each audio language kept
that has no track flagged as forced on the DVD (forced_search.py), then
encoding with the tracks thus set.
"""

import logging
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from grinrip.config.settings import Config
from grinrip.encoding.command import build_command
from grinrip.encoding.encode import EncodeProgress
from grinrip.encoding.forced_search import search_command
from grinrip.encoding.jobs import RipJob
from grinrip.i18n import N_, _
from grinrip.services import HandBrake, UserInterface
from grinrip.tracks.langcodes import language_name
from grinrip.tracks.selection import TrackSelection
from grinrip.tracks.subtitles import ForcedTrack, apply_forced_search, needs_search

logger = logging.getLogger("grinrip")

SEARCH_SHARE = 0.1  # share of a title's progress for each search (fast: nothing is encoded)
SEARCH_REMAINING_TEXT = N_("Time remaining: calculated as soon as encoding starts")

# Progress of the title (0 to 100), text, search in progress? → False to cancel.
TitleProgress = Callable[[float, str, bool], bool]


def encode_jobs(mount_point: Path, name: str, jobs: list[RipJob], config: Config,
                excerpt_seconds: int | None, log_dir: Path, ui: UserInterface, handbrake: HandBrake) -> None:
    """Encode the titles one after the other.

    During the searches, much faster than encoding, the estimate of the
    remaining time is suspended: it would be far too optimistic.
    """
    preset_options = handbrake.prepare_preset(config.preset, log_dir / "preset.json")
    log_path = log_dir / "handbrake.log"
    with ui.progress(_("Encoding {name}").format(name=name)) as window:
        searching = [False]
        for done, job in enumerate(jobs):
            def show(percent: float, text: str, search: bool, done: int = done) -> bool:
                if search and not searching[0]:
                    window.pause_estimate(_(SEARCH_REMAINING_TEXT))
                elif searching[0] and not search:
                    window.resume_estimate()
                searching[0] = search
                window.update((done + percent / 100) / len(jobs) * 100, text)
                return not window.cancelled

            selection = find_forced_subtitles(mount_point, job, preset_options, excerpt_seconds, log_dir, show,
                                              handbrake)
            share = SEARCH_SHARE * len(forced_languages(job.selection))

            def on_progress(progress: EncodeProgress, job: RipJob = job, share: float = share) -> bool:
                text = _("{label}: {percent}%").format(label=job.label, percent=f"{progress.percent:.0f}")
                return show(share * 100 + progress.percent * (1 - share), text, False)

            def command_for(output: Path, job: RipJob = job, selection: TrackSelection = selection) -> list[str]:
                return build_command(mount_point, job.title.index, selection, preset_options,
                                     config.encoder_preset, output, excerpt_seconds)

            handbrake.encode(command_for, job.output, on_progress, log_path)
            logger.info("Done: %s", job.output)


def forced_languages(selection: TrackSelection) -> list[str]:
    """Languages whose forced subtitles are to be searched for, in the order of the audio tracks."""
    return [output.source.language for output in selection.subtitles if needs_search(output)]


def find_forced_subtitles(mount_point: Path, job: RipJob, preset_options: list[str],
                          excerpt_seconds: int | None, log_dir: Path, show: TitleProgress,
                          handbrake: HandBrake) -> TrackSelection:
    """Search for the forced subtitles of each audio language kept; return the tracks to encode."""
    for output in job.selection.subtitles:
        if output.forced and not needs_search(output):
            logger.info("Forced subtitles (%s): DVD track %d (flagged as forced on the DVD, kept whole)",
                        output.source.language, output.source.number)
    found: dict[str, ForcedTrack | None] = {}
    for position, language in enumerate(forced_languages(job.selection)):
        audio = next(track for track in job.selection.audio if track.language == language)
        output = log_dir / "forced_subtitle_search.mkv"
        command = search_command(mount_point, job.title.index, audio.number, preset_options, output, excerpt_seconds)

        def on_search(percent: float, position: int = position, language: str = language) -> bool:
            text = _("{label}: searching for forced subtitles ({language}), {percent}%").format(
                label=job.label, language=language_name(language), percent=f"{percent:.0f}")
            return show((position + percent / 100) * SEARCH_SHARE * 100, text, True)

        found[language] = handbrake.search_forced(command, output, log_dir / "handbrake.log", on_search)
        logger.info("Forced subtitles (%s): %s", language, describe_forced(found[language]))
    subtitles = apply_forced_search(list(job.selection.subtitles), job.title.subtitles, found)
    return replace(job.selection, subtitles=tuple(subtitles))


def describe_forced(track: ForcedTrack | None) -> str:
    if track is None:
        return "none, no forced track"
    kind = "images flagged as forced" if track.flagged_only else "dedicated track, kept whole"
    return f"DVD track {track.number} ({kind})"
