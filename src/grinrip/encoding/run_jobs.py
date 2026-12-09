"""Rip of all the chosen titles, in a single progress window.

For each title (steps.py): search for the forced subtitles of each audio
language kept that has no flagged track on the DVD (forced_step.py), encoding
of the video and the audio by HandBrake into a work file, reading of the
subtitles on the DVD (dvd_subtitles.py), then mkvmerge writes the final film
from the work file and the subtitles (mux.py).
"""

import logging
import shutil
from pathlib import Path

from grinrip.config.settings import Config
from grinrip.disc.ifo import TitleLayout
from grinrip.encoding.command import build_command
from grinrip.encoding.dvd_subtitles import wanted_streams, write_subtitle_files
from grinrip.encoding.encode import EncodeProgress
from grinrip.encoding.estimate import RemainingTime
from grinrip.encoding.forced_step import find_forced_subtitles
from grinrip.encoding.jobs import RipJob
from grinrip.encoding.mux import SubtitleFile, mux_command
from grinrip.encoding.naming import partial_path
from grinrip.encoding.steps import TitlePlan, plan_title
from grinrip.encoding.title_progress import TitleProgress
from grinrip.i18n import _
from grinrip.services import Services

logger = logging.getLogger("grinrip")


def encode_jobs(mount_point: Path, name: str, jobs: list[RipJob], config: Config, excerpt_seconds: int | None,
                log_dir: Path, services: Services) -> None:
    """Rip the titles one after the other."""
    layouts = [services.dvd.read_layout(mount_point, job.title.index) for job in jobs]
    plans = [plan_title(job, layout, excerpt_seconds) for job, layout in zip(jobs, layouts)]
    estimate = RemainingTime([step for plan in plans for step in plan.steps])
    preset_options = services.handbrake.prepare_preset(config.preset, log_dir / "preset.json")
    with services.ui.progress(_("Encoding {name}").format(name=name)) as window:
        first_step = 0
        for done, (job, layout, plan) in enumerate(zip(jobs, layouts, plans)):
            progress = TitleProgress(window, estimate, services.clock, plan, first_step, done, len(jobs))
            _rip_title(mount_point, job, layout, plan, config, preset_options, excerpt_seconds, log_dir, progress,
                       services)
            first_step += len(plan.steps)


def _rip_title(mount_point: Path, job: RipJob, layout: TitleLayout, plan: TitlePlan, config: Config,
               preset_options: list[str], excerpt_seconds: int | None, log_dir: Path, progress: TitleProgress,
               services: Services) -> None:
    selection = find_forced_subtitles(mount_point, job, preset_options, excerpt_seconds, log_dir, progress,
                                      services.handbrake)

    def on_encode(encoding: EncodeProgress) -> bool:
        text = _("{label}: encoding, {percent}%").format(label=job.label, percent=f"{encoding.percent:.0f}")
        return progress.show(plan.encode_step, encoding.percent / 100, text)

    def command_for(output: Path) -> list[str]:
        return build_command(mount_point, job.title.index, selection, preset_options, config.encoder_preset,
                             output, excerpt_seconds)

    video = work_path(job.output)
    subtitle_folder = log_dir / "subtitles"
    try:
        services.handbrake.encode(command_for, video, on_encode, log_dir / "handbrake.log")
        files: list[SubtitleFile] = []
        if selection.subtitles:
            def on_read(fraction: float) -> bool:
                text = _("{label}: reading the subtitles on the DVD, {percent}%").format(
                    label=job.label, percent=f"{fraction * 100:.0f}")
                return progress.show(plan.subtitle_step, fraction, text)

            units = services.dvd.read_subtitles(mount_point, layout, wanted_streams(selection, layout),
                                                excerpt_seconds, on_read)
            files = write_subtitle_files(selection, layout, units, subtitle_folder)
            progress.show(plan.subtitle_step, 1.0, _("{label}: adding the subtitles to the film").format(
                label=job.label))
        _write_film(video, files, job.output, log_dir, services)
    finally:
        video.unlink(missing_ok=True)
        shutil.rmtree(subtitle_folder, ignore_errors=True)
    logger.info("Done: %s", job.output)


def _write_film(video: Path, subtitles: list[SubtitleFile], output: Path, log_dir: Path,
                services: Services) -> None:
    """The final film: the work file with the subtitles added, or the work file itself without subtitles."""
    if not subtitles:
        video.rename(output)
        return
    partial = partial_path(output)
    try:
        services.muxer.mux(mux_command(video, subtitles, partial), log_dir / "mkvmerge.log")
        partial.rename(output)
    finally:
        partial.unlink(missing_ok=True)


def work_path(output: Path) -> Path:
    """Film encoded by HandBrake, before the subtitles are added: hidden, next to the final file."""
    return output.with_name(f".{output.stem}.video{output.suffix}")
