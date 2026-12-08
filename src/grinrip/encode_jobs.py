"""Encodage de tous les titres choisis, dans une seule fenêtre de progression."""

import logging
from pathlib import Path

from grinrip import ui
from grinrip.config import Config
from grinrip.encode import SUBTITLE_SCAN_SHARE, EncodeProgress, encode_to
from grinrip.encode_command import build_command
from grinrip.jobs import RipJob

logger = logging.getLogger("grinrip")

SCAN_REMAINING_TEXT = "Temps restant : calculé dès le début de l'encodage"


def encode_jobs(mount_point: Path, name: str, jobs: list[RipJob], config: Config,
                excerpt_seconds: int | None, log_dir: Path) -> None:
    """Encode les titres l'un après l'autre.

    Pendant la recherche des sous-titres forcés, bien plus rapide que l'encodage,
    l'estimation du temps restant est suspendue : elle serait très optimiste.
    """
    with ui.ProgressWindow(f"Encodage de {name}") as window:
        scanning = [False]
        for done, job in enumerate(jobs):
            def on_progress(progress: EncodeProgress, job: RipJob = job, done: int = done) -> bool:
                if progress.scanning and not scanning[0]:
                    window.pause_estimate(SCAN_REMAINING_TEXT)
                elif scanning[0] and not progress.scanning:
                    window.resume_estimate()
                scanning[0] = progress.scanning
                window.update((done + progress.percent / 100) / len(jobs) * 100, progress_text(job, progress))
                return not window.cancelled

            def command_for(output: Path, job: RipJob = job) -> list[str]:
                return build_command(mount_point, job.title.index, job.selection, config.preset,
                                     config.encoder_preset, output, excerpt_seconds)

            encode_to(command_for, job.output, on_progress, log_dir / "handbrake.log")
            logger.info("Terminé : %s", job.output)


def progress_text(job: RipJob, progress: EncodeProgress) -> str:
    if progress.scanning:
        scan_percent = progress.percent / SUBTITLE_SCAN_SHARE
        return f"{job.label} : recherche des sous-titres forcés, {scan_percent:.0f} %"
    return f"{job.label} : {progress.percent:.0f} %"
