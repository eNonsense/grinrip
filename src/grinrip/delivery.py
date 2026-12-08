"""Fin du rip : copie vers le disque réseau, puis ouverture du dossier des films.

Les deux étapes sont facultatives ([transfer] enabled et [general] open_destination).
"""

import logging
import subprocess
from collections.abc import Callable
from pathlib import Path
from urllib.parse import quote

from grinrip import ui
from grinrip.config import Config
from grinrip.transfer import TransferError, copy_file

logger = logging.getLogger("grinrip")

# Lance le gestionnaire de fichiers sans attendre qu'il se ferme.
Opener = Callable[[list[str]], object]


def copy_all(files: list[Path], config: Config, log_dir: Path) -> bool:
    """Copie les films vers le disque réseau ; renvoie False (après un message) en cas d'échec.

    Les films restent sur le disque local dans tous les cas.
    """
    host = config.transfer.host
    log_path = log_dir / "transfer.log"
    with ui.ProgressWindow(f"Copie vers {host}") as window:
        for done, path in enumerate(files):
            def on_progress(fraction: float, path: Path = path, done: int = done) -> bool:
                window.update((done + fraction) / len(files) * 100,
                              f"Copie de {path.name} vers {host} : {fraction * 100:.0f} %")
                return not window.cancelled

            on_progress(0.0)
            try:
                copy_file(config.transfer, path, on_progress, log_path)
            except TransferError as error:
                logger.error("Copie de %s : %s", path.name, error)
                ui.show_error(f"Le film est encodé, mais sa copie vers {host} a échoué : {error}\n\n"
                              f"Il est conservé ici : {path}\nDétails : {log_path}")
                return False
            logger.info("Copié vers %s : %s", host, path.name)
        window.update(100, "Copie terminée.")
    return True


def destination_location(config: Config, copied: bool) -> str:
    """Dossier à montrer : celui du disque réseau (adresse sftp://) si les films y ont été copiés."""
    if not copied:
        return str(config.destination)
    port = f":{config.transfer.port}" if config.transfer.port else ""
    return f"sftp://{config.transfer.host}{port}{quote(config.transfer.remote_path)}"


def start_detached(command: list[str]) -> subprocess.Popen:
    return subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            start_new_session=True)


def open_destination(config: Config, copied: bool, start: Opener | None = None) -> None:
    """Ouvre le dossier des films dans Thunar.

    Thunar plutôt que xdg-open : selon le système, xdg-open peut confier les
    dossiers à un autre programme (analyseur de disque…). Thunar ouvre aussi les
    adresses sftp:// avec la clé SSH, grâce à GVFS.
    """
    location = destination_location(config, copied)
    try:
        (start or start_detached)(["thunar", location])
    except OSError as error:
        logger.warning("Ouverture du dossier %s impossible : %s", location, error)
        return
    logger.info("Dossier ouvert : %s", location)
