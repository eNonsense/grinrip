"""Commande rip : le scénario complet, de l'insertion du DVD à son éjection.

DVD vidéo ? → analyse → question → langue d'origine → encodage de chaque titre
→ éjection → copie vers le disque réseau → ouverture du dossier des films (ces
deux dernières étapes si activées). Si la copie est activée, le disque réseau
est vérifié avant tout. En cas d'échec : éjection et message d'erreur ; un échec
de copie laisse le film sur le disque local. Sur « Non », ou
annulation pendant l'encodage : arrêt sans éjection ni message. Un DVD que le
lecteur recharge (démonté puis remonté) ne redemande rien après un « Non »
(voir refusals.py) et ne provoque pas d'erreur s'il disparaît pendant l'analyse.
"""

import logging
from pathlib import Path

from grinrip.config.settings import Config, ConfigError, load_config
from grinrip.delivery import finish
from grinrip.delivery.transfer import TransferError, check_remote
from grinrip.disc import drive
from grinrip.disc.checked_scan import DiscVanished, scan_present_disc
from grinrip.disc.refusals import recently_refused, remember_refusal
from grinrip.disc.scan import ScanError
from grinrip.disc.titles import select_titles
from grinrip.encoding.encode import EncodeCancelled, EncodeError
from grinrip.encoding.jobs import RipJob, describe_job, plan_jobs
from grinrip.encoding.run_jobs import encode_jobs
from grinrip.system.logs import close_logging, default_log_dir, setup_logging, single_instance
from grinrip.tracks.language import candidate_languages
from grinrip.tracks.tmdb import find_original_language
from grinrip.ui import interaction

logger = logging.getLogger("grinrip")

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_CANCELLED = 2


class RemoteUnreachable(Exception):
    """Copie activée mais disque réseau injoignable ; le message explique quoi faire."""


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
        if not drive.is_video_dvd(mount_point):
            logger.info("Pas un DVD vidéo (pas de dossier VIDEO_TS) : arrêt.")
            return EXIT_OK
        device = drive.find_device(mount_point)
        try:
            return _rip(mount_point, device, config_path, excerpt_seconds, log_dir)
        except EncodeCancelled:
            logger.info("Encodage annulé par l'utilisateur.")
            return EXIT_CANCELLED
        except RemoteUnreachable as error:
            logger.error("Disque réseau injoignable : rip abandonné.")
            _fail(device, str(error), log_file, config_path)
            return EXIT_FAILED
        except DiscVanished as error:  # le remontage du DVD relancera grinrip
            logger.warning("Le DVD a disparu pendant l'analyse (%s) : arrêt sans message.", error)
            return EXIT_OK
        except (ConfigError, ScanError, EncodeError) as error:
            logger.error("Échec : %s", error)
            fixable = config_path if isinstance(error, ConfigError) else None  # bouton « Modifier la configuration »
            _fail(device, f"Le rip a échoué : {error}", log_file, fixable)
            return EXIT_FAILED
        except Exception:
            logger.exception("Erreur inattendue")
            _fail(device, "Le rip a échoué : Erreur inattendue.", log_file)
            return EXIT_FAILED


def _rip(mount_point: Path, device: str | None, config_path: Path, excerpt_seconds: int | None,
         log_dir: Path) -> int:
    config = load_config(config_path)
    name = drive.disc_name(mount_point, device)
    if recently_refused(log_dir, name):
        logger.info("DVD « %s » refusé il y a peu (disque remonté par le système) : arrêt.", name)
        return EXIT_CANCELLED
    scan = scan_present_disc(mount_point)
    titles = select_titles(scan, config.episode_min_minutes)
    logger.info("DVD « %s » : titres %s choisis.", name, [t.index for t in titles])
    if config.transfer.enabled:
        _check_remote(config, config_path)
    if not interaction.ask_rip(name, config.dialog_timeout, len(titles)):
        logger.info("Rip refusé par l'utilisateur.")
        remember_refusal(log_dir, name)
        return EXIT_CANCELLED
    match = find_original_language(name, config.tmdb_api_key, candidate_languages(titles[0].audio))
    logger.info("TMDb : %s", f"{match.title} (VO {match.original_language})" if match else "aucun résultat")
    jobs = plan_jobs(titles, name, match.original_language if match else None, config)
    for job in jobs:
        logger.info("Encodage prévu : %s", describe_job(job))
    encode_jobs(mount_point, name, jobs, config, excerpt_seconds, log_dir)
    if device is not None:
        _eject(device)
    copied = config.transfer.enabled and finish.copy_all([job.output for job in jobs], config, log_dir)
    if config.open_destination:
        finish.open_destination(config, copied)
    return EXIT_FAILED if config.transfer.enabled and not copied else EXIT_OK


def _check_remote(config: Config, config_path: Path) -> None:
    """Vérifie, avant la question, que la copie prévue pourra se faire."""
    try:
        check_remote(config.transfer)
    except TransferError as error:
        logger.error("Vérification du disque réseau : %s", error)
        raise RemoteUnreachable(
            f"Le DVD n'a pas été rippé : la copie vers le disque réseau est activée, mais {error}\n\n"
            f"Pour ripper ce DVD, avec « Modifier la configuration » (onglet Copie réseau)\n"
            f"ou dans la section [transfer] de {config_path} :\n"
            "• soit désactivez la copie : enabled = no ;\n"
            "• soit corrigez host, port et remote_path, puis vérifiez la clé SSH.\n"
            "Réinsérez ensuite le DVD."
        ) from error
    logger.info("Disque réseau joignable : %s:%s", config.transfer.host, config.transfer.remote_path)


def _fail(device: str | None, message: str, log_file: Path, config_path: Path | None = None) -> None:
    """Éjecte le DVD et explique l'échec ; avec `config_path`, propose d'ouvrir l'éditeur de configuration."""
    ejected = device is not None and _eject(device)
    interaction.show_error(f"{message}\n\n" + ("Le DVD a été éjecté.\n" if ejected else "")
                  + f"Détails : {log_file}", config_path)


def _eject(device: str) -> bool:
    if drive.eject(device):
        logger.info("DVD éjecté.")
        return True
    logger.warning("Éjection impossible : %s", device)
    return False
