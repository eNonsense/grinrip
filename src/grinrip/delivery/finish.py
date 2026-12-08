"""Fin du rip : copie vers le disque réseau, puis ouverture du dossier des films.

Les deux étapes sont facultatives ([transfer] enabled et [general] open_destination).
"""

import logging
from pathlib import Path
from urllib.parse import quote

from grinrip.config.settings import Config
from grinrip.delivery.transfer import TransferError
from grinrip.services import FileManager, NetworkCopy, UserInterface

logger = logging.getLogger("grinrip")


def copy_all(files: list[Path], config: Config, log_dir: Path, ui: UserInterface, network_copy: NetworkCopy) -> bool:
    """Copie les films vers le disque réseau ; renvoie False (après un message) en cas d'échec.

    Les films restent sur le disque local dans tous les cas.
    """
    host = config.transfer.host
    log_path = log_dir / "transfer.log"
    with ui.progress(f"Copie vers {host}") as window:
        for done, path in enumerate(files):
            def on_progress(fraction: float, path: Path = path, done: int = done) -> bool:
                window.update((done + fraction) / len(files) * 100,
                              f"Copie de {path.name} vers {host} : {fraction * 100:.0f} %")
                return not window.cancelled

            on_progress(0.0)
            try:
                network_copy.copy(config.transfer, path, on_progress, log_path)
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


def open_destination(config: Config, copied: bool, file_manager: FileManager) -> None:
    """Ouvre le dossier des films dans le gestionnaire de fichiers ; un échec n'est pas grave."""
    location = destination_location(config, copied)
    try:
        file_manager.open_folder(location)
    except OSError as error:
        logger.warning("Ouverture du dossier %s impossible : %s", location, error)
        return
    logger.info("Dossier ouvert : %s", location)
