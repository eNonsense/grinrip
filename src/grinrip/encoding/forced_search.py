"""Recherche des sous-titres forcés d'une langue par HandBrake, avant l'encodage.

HandBrake sait trouver les sous-titres forcés (« Foreign Audio Search ») : il lit
toutes les pistes de sous-titres de la langue de la première piste audio et
retient soit des images marquées « forcées », soit une piste dédiée, utilisée 10 %
du temps ou moins. Il ne le fait que pour une langue à la fois : grinrip le lance
donc une fois par langue audio gardée, en mettant cette langue en première piste
audio, et l'arrête dès que la recherche est finie, avant tout encodage.

Le résultat se lit dans le journal de HandBrake (format non documenté, HandBrake 1.7) :
  Subtitle track 14 (id 0x2ebd) 'English (Wide Screen) [VOBSUB]': 1 hits (0 forced)
  Found a subtitle candidate with id 0x2ebd
Le numéro « track » commence à 0 : c'est la piste 15 du DVD.
"""

import re
from collections.abc import Callable
from pathlib import Path

from grinrip.encoding.encode import EncodeCancelled, EncodeError, Starter, raw_progress, start_handbrake
from grinrip.tracks.subtitles import ForcedTrack

CANDIDATE_PATTERN = re.compile(r"Found a subtitle candidate with id (0x[0-9a-fA-F]+)")
HITS_PATTERN = re.compile(r"Subtitle track (\d+) \(id (0x[0-9a-fA-F]+)\) '.*': (\d+) hits \((\d+) forced\)")

# Reçoit l'avancement de la recherche (0 à 100) ; renvoie False pour annuler.
SearchProgress = Callable[[float], bool]


def search_command(mount_point: Path, title: int, audio_track: int, preset_options: list[str],
                   output: Path, stop_after_seconds: int | None = None) -> list[str]:
    """Commande qui cherche les sous-titres forcés dans la langue de la piste audio `audio_track`."""
    command = [
        "HandBrakeCLI", "--input", str(mount_point), "--title", str(title), *preset_options,
        "--format", "av_mkv", "--output", str(output), "--audio", str(audio_track),
        "--subtitle", "scan", "--subtitle-forced=1", "--subtitle-burned=none",
    ]
    if stop_after_seconds:
        command += ["--stop-at", f"seconds:{stop_after_seconds}"]
    return command


def parse_search_log(text: str) -> ForcedTrack | None:
    """Piste retenue par HandBrake, lue dans son journal ; None s'il n'en a retenu aucune."""
    candidates = CANDIDATE_PATTERN.findall(text)
    if not candidates:
        return None
    for track, track_id, _hits, forced in HITS_PATTERN.findall(text):
        if track_id.lower() == candidates[-1].lower():
            return ForcedTrack(number=int(track) + 1, flagged_only=int(forced) > 0)
    return None


def search_forced(command: list[str], output: Path, log_path: Path, on_progress: SearchProgress,
                  start: Starter = start_handbrake) -> ForcedTrack | None:
    """Lance la recherche et arrête HandBrake dès qu'il passe à l'encodage ; le fichier commencé est supprimé.

    La recherche est la tâche 1 de 2 ; si HandBrake annonce une seule tâche, il n'avait
    aucune piste à examiner dans cette langue et commence directement l'encodage.
    """
    offset = log_path.stat().st_size if log_path.exists() else 0
    stopped = False
    with log_path.open("ab") as log:
        process = start(command, log)
        try:
            assert process.stdout is not None
            for task, count, percent in raw_progress(process.stdout):
                if count == 1 or task > 1:
                    stopped = True
                    break
                if not on_progress(percent):
                    stopped = True
                    raise EncodeCancelled()
        finally:
            if stopped and process.poll() is None:
                process.terminate()
            code = process.wait()
            output.unlink(missing_ok=True)
    if not stopped and code != 0:
        raise EncodeError(f"HandBrakeCLI a échoué pendant la recherche des sous-titres forcés (code {code}).")
    return parse_search_log(_read_from(log_path, offset))


def _read_from(path: Path, offset: int) -> str:
    with path.open("rb") as log:
        log.seek(offset)
        return log.read().decode("utf-8", errors="replace")
