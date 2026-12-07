"""Commande rip : le scénario complet, de l'insertion du DVD à son éjection.

DVD vidéo ? → analyse → question → langue d'origine → encodage de chaque titre
→ éjection → copie vers le disque réseau si activée. En cas d'échec : éjection
et message d'erreur ; un échec de copie laisse le film sur le disque local. Sur « Non », ou
annulation pendant l'encodage : arrêt sans éjection ni message.
"""

import logging
from pathlib import Path

from grinrip import disc, ui
from grinrip.config import Config, ConfigError, load_config
from grinrip.encode import EncodeCancelled, EncodeError, encode_to
from grinrip.encode_command import build_command
from grinrip.jobs import RipJob, describe_job, plan_jobs
from grinrip.language import candidate_languages
from grinrip.logs import close_logging, default_log_dir, setup_logging, single_instance
from grinrip.scan import ScanError, scan_disc
from grinrip.titles import select_titles
from grinrip.tmdb import find_original_language
from grinrip.transfer import TransferError, copy_file

logger = logging.getLogger("grinrip")

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_CANCELLED = 2


def run_rip(mount_point: Path, config_path: Path, excerpt_seconds: int | None = None,
            log_dir: Path | None = None, console: bool = True) -> int:
    log_dir = log_dir or default_log_dir()
    log_file = setup_logging(log_dir, console)
    logger.info("Lancement : %s", mount_point)
    try:
        return _run_locked(mount_point, config_path, excerpt_seconds, log_dir, log_file)
    finally:
        close_logging()


def _run_locked(mount_point: Path, config_path: Path, excerpt_seconds: int | None,
                log_dir: Path, log_file: Path) -> int:
    with single_instance(log_dir) as alone:
        if not alone:
            logger.warning("Un rip est déjà en cours : arrêt.")
            return EXIT_OK
        if not disc.is_video_dvd(mount_point):
            logger.info("Pas un DVD vidéo (pas de dossier VIDEO_TS) : arrêt.")
            return EXIT_OK
        device = disc.find_device(mount_point)
        try:
            return _rip(mount_point, device, config_path, excerpt_seconds, log_dir)
        except EncodeCancelled:
            logger.info("Encodage annulé par l'utilisateur.")
            return EXIT_CANCELLED
        except (ConfigError, ScanError, EncodeError) as error:
            logger.error("Échec : %s", error)
            _fail(device, str(error), log_file)
            return EXIT_FAILED
        except Exception:
            logger.exception("Erreur inattendue")
            _fail(device, "Erreur inattendue.", log_file)
            return EXIT_FAILED


def _rip(mount_point: Path, device: str | None, config_path: Path, excerpt_seconds: int | None,
         log_dir: Path) -> int:
    config = load_config(config_path)
    name = disc.disc_name(mount_point, device)
    scan = scan_disc(mount_point)
    titles = select_titles(scan, config.episode_min_minutes)
    logger.info("DVD « %s » : titres %s choisis.", name, [t.index for t in titles])
    if not ui.ask_rip(name, config.dialog_timeout, len(titles)):
        logger.info("Rip refusé par l'utilisateur.")
        return EXIT_CANCELLED
    match = find_original_language(name, config.tmdb_api_key, candidate_languages(titles[0].audio))
    logger.info("TMDb : %s", f"{match.title} (VO {match.original_language})" if match else "aucun résultat")
    jobs = plan_jobs(titles, name, match.original_language if match else None, config)
    for job in jobs:
        logger.info("Encodage prévu : %s", describe_job(job))
    _encode_all(mount_point, name, jobs, config, excerpt_seconds, log_dir)
    if device is not None:
        _eject(device)
    if not config.transfer.enabled:
        return EXIT_OK
    return _transfer_all([job.output for job in jobs], config, log_dir)


def _transfer_all(files: list[Path], config: Config, log_dir: Path) -> int:
    """Copie les films vers le disque réseau ; en cas d'échec, ils restent sur le disque local."""
    host = config.transfer.host
    with ui.ProgressWindow(f"Copie vers {host}") as window:
        for done, path in enumerate(files):
            window.update(done / len(files) * 100, f"Copie de {path.name} vers {host}…")
            try:
                copy_file(config.transfer, path, lambda: not window.cancelled, log_dir / "transfer.log")
            except TransferError as error:
                logger.error("Copie de %s : %s", path.name, error)
                ui.show_error(f"Le film est encodé, mais sa copie vers {host} a échoué : {error}\n\n"
                              f"Il est conservé ici : {path}\nDétails : {log_dir / 'transfer.log'}")
                return EXIT_FAILED
            logger.info("Copié vers %s : %s", host, path.name)
        window.update(100, "Copie terminée.")
    return EXIT_OK


def _encode_all(mount_point: Path, name: str, jobs: list[RipJob], config: Config,
                excerpt_seconds: int | None, log_dir: Path) -> None:
    """Encode les titres l'un après l'autre, dans une seule fenêtre de progression."""
    with ui.ProgressWindow(f"Encodage de {name}") as window:
        for done, job in enumerate(jobs):
            def on_progress(percent: float, job: RipJob = job, done: int = done) -> bool:
                window.update((done + percent / 100) / len(jobs) * 100, f"{job.label} : {percent:.0f} %")
                return not window.cancelled

            def command_for(output: Path, job: RipJob = job) -> list[str]:
                return build_command(mount_point, job.title.index, job.selection, config.preset,
                                     config.encoder_preset, output, excerpt_seconds)

            encode_to(command_for, job.output, on_progress, log_dir / "handbrake.log")
            logger.info("Terminé : %s", job.output)


def _fail(device: str | None, message: str, log_file: Path) -> None:
    ejected = device is not None and _eject(device)
    ui.show_error(f"Le rip a échoué : {message}\n\n" + ("Le DVD a été éjecté.\n" if ejected else "")
                  + f"Détails : {log_file}")


def _eject(device: str) -> bool:
    if disc.eject(device):
        logger.info("DVD éjecté.")
        return True
    logger.warning("Éjection impossible : %s", device)
    return False
