"""Exécution de l'encodage avec HandBrakeCLI, suivi de la progression et annulation."""

import re
import subprocess
from dataclasses import dataclass
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import IO

from grinrip.encoding.naming import partial_path

# Exemple de ligne : « Encoding: task 1 of 1, 42.17 % (130.2 fps, avg 128.9 fps, ETA 00h03m12s) »
PROGRESS_PATTERN = re.compile(r"Encoding: task (\d+) of (\d+), ([\d.]+) %")



@dataclass(frozen=True)
class EncodeProgress:
    percent: float  # avancement de l'encodage du titre, de 0 à 100


# Reçoit l'avancement ; renvoie False pour annuler l'encodage.
ProgressCallback = Callable[[EncodeProgress], bool]
# Lance HandBrakeCLI : (commande, fichier où écrire son journal) → processus.
Starter = Callable[[list[str], IO[bytes] | None], subprocess.Popen]


class EncodeError(Exception):
    """Échec de l'encodage ; le message est destiné à l'utilisateur."""


class EncodeCancelled(Exception):
    """Encodage annulé par l'utilisateur."""


def start_handbrake(command: list[str], log: IO[bytes] | None) -> subprocess.Popen:
    return subprocess.Popen(command, stdout=subprocess.PIPE, stderr=log or subprocess.DEVNULL)


def encode_to(
    command_for: Callable[[Path], list[str]],
    final_path: Path,
    on_progress: ProgressCallback,
    log_path: Path | None = None,
    start: Starter = start_handbrake,
) -> None:
    """Encode dans NOM.mkv.part, puis renomme en NOM.mkv une fois terminé.

    `command_for` construit la commande pour un fichier de sortie donné. En cas
    d'échec ou d'annulation, le fichier temporaire est supprimé.
    """
    partial = partial_path(final_path)
    final_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        _run(command_for(partial), on_progress, log_path, start)
        if not partial.exists() or partial.stat().st_size == 0:
            raise EncodeError("HandBrakeCLI n'a produit aucun fichier.")
        partial.rename(final_path)
    finally:
        partial.unlink(missing_ok=True)


def _run(command: list[str], on_progress: ProgressCallback, log_path: Path | None, start: Starter) -> None:
    log = log_path.open("ab") if log_path else None
    try:
        process = start(command, log)
        assert process.stdout is not None
        for progress in progress_values(process.stdout):
            if not on_progress(progress):
                process.terminate()
                process.wait()
                raise EncodeCancelled()
        code = process.wait()
    finally:
        if log:
            log.close()
    if code != 0:
        raise EncodeError(f"HandBrakeCLI a échoué (code {code}).")


def progress_values(stream: IO[bytes]) -> Iterator[EncodeProgress]:
    """Avancement du titre ; avec plusieurs tâches (task 1 of 2…), ramené à l'ensemble du titre."""
    for task, count, percent in raw_progress(stream):
        yield EncodeProgress(((task - 1) + percent / 100) / count * 100)


def raw_progress(stream: IO[bytes]) -> Iterator[tuple[int, int, float]]:
    """(tâche, nombre de tâches, pourcentage de la tâche), lus dans la sortie de HandBrakeCLI.

    HandBrake réécrit sa ligne de progression avec « \\r » ; les lignes sont donc
    découpées sur « \\r » comme sur « \\n ».
    """
    pending = ""
    for chunk in iter(lambda: stream.read1(4096), b""):  # type: ignore[attr-defined]
        pending += chunk.decode("utf-8", errors="replace")
        *lines, pending = re.split(r"[\r\n]", pending)
        for line in lines:
            match = PROGRESS_PATTERN.search(line)
            if match:
                yield int(match[1]), int(match[2]), float(match[3])
