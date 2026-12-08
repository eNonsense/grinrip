"""Encodage de tous les titres choisis, dans une seule fenêtre de progression.

Pour chaque titre : recherche des sous-titres forcés de chaque langue audio gardée
(forced_search.py), puis encodage avec les pistes ainsi fixées.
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
from grinrip.services import HandBrake, UserInterface
from grinrip.tracks.langcodes import language_name
from grinrip.tracks.selection import TrackSelection
from grinrip.tracks.subtitles import ForcedTrack, apply_forced_search

logger = logging.getLogger("grinrip")

SEARCH_SHARE = 0.1  # part de l'avancement d'un titre pour chaque recherche (rapide : rien n'est encodé)
SEARCH_REMAINING_TEXT = "Temps restant : calculé dès le début de l'encodage"

# Avancement du titre (0 à 100), texte, recherche en cours ? → False pour annuler.
TitleProgress = Callable[[float, str, bool], bool]


def encode_jobs(mount_point: Path, name: str, jobs: list[RipJob], config: Config,
                excerpt_seconds: int | None, log_dir: Path, ui: UserInterface, handbrake: HandBrake) -> None:
    """Encode les titres l'un après l'autre.

    Pendant les recherches, bien plus rapides que l'encodage, l'estimation du
    temps restant est suspendue : elle serait très optimiste.
    """
    preset_options = handbrake.prepare_preset(config.preset, log_dir / "preset.json")
    log_path = log_dir / "handbrake.log"
    with ui.progress(f"Encodage de {name}") as window:
        searching = [False]
        for done, job in enumerate(jobs):
            def show(percent: float, text: str, search: bool, done: int = done) -> bool:
                if search and not searching[0]:
                    window.pause_estimate(SEARCH_REMAINING_TEXT)
                elif searching[0] and not search:
                    window.resume_estimate()
                searching[0] = search
                window.update((done + percent / 100) / len(jobs) * 100, text)
                return not window.cancelled

            selection = find_forced_subtitles(mount_point, job, preset_options, excerpt_seconds, log_dir, show,
                                              handbrake)
            share = SEARCH_SHARE * len(forced_languages(job.selection))

            def on_progress(progress: EncodeProgress, job: RipJob = job, share: float = share) -> bool:
                return show(share * 100 + progress.percent * (1 - share), f"{job.label} : {progress.percent:.0f} %", False)

            def command_for(output: Path, job: RipJob = job, selection: TrackSelection = selection) -> list[str]:
                return build_command(mount_point, job.title.index, selection, preset_options,
                                     config.encoder_preset, output, excerpt_seconds)

            handbrake.encode(command_for, job.output, on_progress, log_path)
            logger.info("Terminé : %s", job.output)


def forced_languages(selection: TrackSelection) -> list[str]:
    """Langues dont les sous-titres forcés sont à chercher, dans l'ordre des pistes audio."""
    return [output.source.language for output in selection.subtitles if output.forced]


def find_forced_subtitles(mount_point: Path, job: RipJob, preset_options: list[str],
                          excerpt_seconds: int | None, log_dir: Path, show: TitleProgress,
                          handbrake: HandBrake) -> TrackSelection:
    """Cherche les sous-titres forcés de chaque langue audio gardée ; renvoie les pistes à encoder."""
    found: dict[str, ForcedTrack | None] = {}
    for position, language in enumerate(forced_languages(job.selection)):
        audio = next(track for track in job.selection.audio if track.language == language)
        output = log_dir / "recherche_sous_titres.mkv"
        command = search_command(mount_point, job.title.index, audio.number, preset_options, output, excerpt_seconds)

        def on_search(percent: float, position: int = position, language: str = language) -> bool:
            text = f"{job.label} : recherche des sous-titres forcés ({language_name(language).lower()}), {percent:.0f} %"
            return show((position + percent / 100) * SEARCH_SHARE * 100, text, True)

        found[language] = handbrake.search_forced(command, output, log_dir / "handbrake.log", on_search)
        logger.info("Sous-titres forcés (%s) : %s", language, describe_forced(found[language]))
    subtitles = apply_forced_search(list(job.selection.subtitles), job.title.subtitles, found)
    return replace(job.selection, subtitles=tuple(subtitles))


def describe_forced(track: ForcedTrack | None) -> str:
    if track is None:
        return "aucun, pas de piste forcée"
    kind = "images marquées « forcées »" if track.flagged_only else "piste dédiée, gardée entière"
    return f"piste {track.number} du DVD ({kind})"
