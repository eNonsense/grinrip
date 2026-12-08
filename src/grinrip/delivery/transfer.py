"""Copie des films encodés vers un disque réseau, avec rsync, scp ou sftp.

L'authentification se fait par clé SSH. BatchMode interdit toute question (mot
de passe, phrase de passe) : grinrip tourne sans terminal pour y répondre.
Le fichier local est toujours conservé, que la copie réussisse ou non.

Selon la méthode, un fichier incomplet ne prend jamais le nom final :
- rsync écrit dans un fichier temporaire caché, renommé à la fin ;
- sftp envoie NOM.mkv.part puis le renomme (convient aux comptes « sftp seul ») ;
- scp écrit directement sous le nom final : une copie interrompue laisse un fichier tronqué.
"""

import shlex
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import IO

from grinrip.config.settings import TransferSettings
from grinrip.delivery.read_progress import read_fraction

SSH_OPTIONS = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=20"]
POLL_SECONDS = 0.5
CHECK_TIMEOUT_SECONDS = 60


class TransferError(Exception):
    """Échec de la copie ; le message est destiné à l'utilisateur."""


@dataclass(frozen=True)
class TransferCommand:
    args: list[str]
    stdin: str | None = None  # commandes lues par sftp


# Reçoit la part déjà copiée (0 à 1) ; renvoie False pour interrompre la copie.
CopyProgress = Callable[[float], bool]
# Lance la copie : (commande, fichier où écrire son journal) → processus.
Starter = Callable[[TransferCommand, IO[bytes] | None], subprocess.Popen]


def ssh_options(settings: TransferSettings) -> list[str]:
    """Options communes à ssh, scp, sftp et rsync ; le port n'est imposé que s'il est réglé."""
    port = ["-o", f"Port={settings.port}"] if settings.port else []
    return [*SSH_OPTIONS, *port]


def remote_file(settings: TransferSettings, local: Path) -> str:
    return str(PurePosixPath(settings.remote_path) / local.name)


def build_command(settings: TransferSettings, local: Path) -> TransferCommand:
    target = remote_file(settings, local)
    if settings.method == "rsync":
        return TransferCommand(["rsync", "-e", "ssh " + " ".join(ssh_options(settings)), "--",
                                str(local), f"{settings.host}:{target}"])
    if settings.method == "scp":
        return TransferCommand(["scp", *ssh_options(settings), "--", str(local), f"{settings.host}:{target}"])
    partial = target + ".part"
    script = (f"put {sftp_quote(str(local))} {sftp_quote(partial)}\n"
              f"rename {sftp_quote(partial)} {sftp_quote(target)}\n")
    return TransferCommand(["sftp", *ssh_options(settings), "-b", "-", settings.host], script)


def check_command(settings: TransferSettings) -> TransferCommand:
    """Commande qui réussit si le dossier distant existe et que la connexion par clé fonctionne.

    rsync a besoin d'un shell distant : on le vérifie avec ssh. Pour scp et sftp,
    le compte peut être limité au SFTP : on y entre dans le dossier avec « cd ».
    """
    if settings.method == "rsync":
        return TransferCommand(["ssh", *ssh_options(settings), settings.host,
                                "test -d " + shlex.quote(settings.remote_path)])
    return TransferCommand(["sftp", *ssh_options(settings), "-b", "-", settings.host],
                           f"cd {sftp_quote(settings.remote_path)}\n")


def check_remote(settings: TransferSettings, run: Callable[..., subprocess.CompletedProcess] = subprocess.run) -> None:
    """Vérifie que le dossier distant est joignable ; lève TransferError sinon."""
    command = check_command(settings)
    where = f"{settings.host}:{settings.remote_path}"  # sans le port : plus lisible
    try:
        result = run(command.args, input=command.stdin or "", capture_output=True, text=True,
                     timeout=CHECK_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        raise TransferError(f"le disque réseau {where} ne répond pas.") from None
    if result.returncode != 0:
        raise TransferError(f"le dossier {where} est injoignable ({error_detail(result.stderr)}).")


def error_detail(stderr: str) -> str:
    """La ligne d'erreur utile de ssh ou sftp ; « Connection closed », qui suit toujours, n'apprend rien."""
    lines = [line.strip() for line in stderr.splitlines() if line.strip()]
    useful = [line for line in lines if line != "Connection closed"]
    return (useful or lines or ["sans détail"])[-1]


def sftp_quote(text: str) -> str:
    """Argument d'une commande sftp, entre guillemets (espaces, accents, guillemets)."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def start_copy(command: TransferCommand, log: IO[bytes] | None) -> subprocess.Popen:
    process = subprocess.Popen(
        command.args, stdin=subprocess.PIPE if command.stdin else subprocess.DEVNULL,
        stdout=log or subprocess.DEVNULL, stderr=log or subprocess.DEVNULL,
    )
    if command.stdin and process.stdin:
        process.stdin.write(command.stdin.encode("utf-8"))
        process.stdin.close()
    return process


def copy_file(settings: TransferSettings, local: Path, on_progress: CopyProgress,
              log_path: Path | None = None, start: Starter = start_copy) -> None:
    """Copie `local` vers le disque réseau ; `on_progress` renvoie False pour l'interrompre."""
    log = log_path.open("ab") if log_path else None
    try:
        process = start(build_command(settings, local), log)
        copied = [0.0]  # la plus grande part lue : la barre ne recule pas quand le fichier est refermé

        def tick() -> bool:
            copied[0] = max(copied[0], _read_fraction(process, local))
            return on_progress(copied[0])

        code = _wait(process, tick)
    finally:
        if log:
            log.close()
    if code is None:
        raise TransferError("copie annulée")
    if code != 0:
        raise TransferError(f"{settings.method} a échoué (code {code}) vers {settings.host}.")


def _read_fraction(process: subprocess.Popen, local: Path) -> float:
    """Part du fichier lue par la commande de copie ; 0 si elle ne l'a pas ouvert."""
    pid = getattr(process, "pid", None)
    fraction = read_fraction(pid, local) if isinstance(pid, int) else None
    return fraction if fraction is not None else 0.0


def _wait(process: subprocess.Popen, keep_going: Callable[[], bool]) -> int | None:
    """Code de sortie du processus, ou None s'il a été interrompu."""
    while True:
        try:
            return process.wait(timeout=POLL_SECONDS)
        except subprocess.TimeoutExpired:
            if not keep_going():
                process.terminate()
                process.wait()
                return None
