"""Rip command: the complete scenario, from DVD insertion to its ejection.

Video DVD? → scan → TMDb (title, year, original language) → rip question, with
the file name → encoding of each title → ejection → copy to the network disk →
opening of the films folder (these last two steps if enabled). If the copy is enabled, the network disk is
checked first of all. On failure: ejection and error message; a copy failure
leaves the film on the local disk. On "No", or cancellation during encoding:
stop without ejection or message. A DVD that the drive reloads (unmounted then
remounted) asks nothing again after a "No" (see refusals.py) and causes no
error if it disappears during the scan.

The external tools (drive, HandBrakeCLI, windows, copy, TMDb…) come through
`services` (see services.py): the scenario never calls them directly.
"""

import logging
from pathlib import Path

from grinrip.config.settings import Config, ConfigError, load_config
from grinrip.delivery.finish import copy_all, open_destination
from grinrip.delivery.transfer import TransferError
from grinrip.disc.checked_scan import DiscVanished, scan_present_disc
from grinrip.disc.refusals import recently_refused, remember_refusal
from grinrip.disc.scan import ScanError
from grinrip.disc.titles import select_titles
from grinrip.encoding.encode import EncodeCancelled, EncodeError
from grinrip.encoding.jobs import RipJob, describe_job, plan_jobs
from grinrip.encoding.naming import clean_name, proposed_name
from grinrip.encoding.run_jobs import encode_jobs
from grinrip.i18n import _
from grinrip.services import Services
from grinrip.system.logs import close_logging, default_log_dir, setup_logging, single_instance
from grinrip.tracks.language import candidate_languages

logger = logging.getLogger("grinrip")

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_CANCELLED = 2


class RemoteUnreachable(Exception):
    """Copy enabled but network disk unreachable; the message explains what to do."""


def run_rip(mount_point: Path, config_path: Path, services: Services, excerpt_seconds: int | None = None,
            log_dir: Path | None = None, console: bool = True) -> int:
    log_dir = log_dir or default_log_dir()
    log_file = setup_logging(log_dir, console)
    logger.info("Started: %s", mount_point)
    try:
        return _run_locked(mount_point, config_path, services, excerpt_seconds, log_dir, log_file)
    finally:
        close_logging()


def _run_locked(mount_point: Path, config_path: Path, services: Services, excerpt_seconds: int | None,
                log_dir: Path, log_file: Path) -> int:
    with single_instance(log_dir) as alone:
        if not alone:
            logger.warning("A rip is already running: stopping.")
            return EXIT_OK
        if not services.drive.is_video_dvd(mount_point):
            logger.info("Not a video DVD (no VIDEO_TS folder): stopping.")
            return EXIT_OK
        device = services.drive.find_device(mount_point)
        try:
            return _rip(mount_point, device, config_path, services, excerpt_seconds, log_dir)
        except EncodeCancelled:
            logger.info("Encoding cancelled by the user.")
            return EXIT_CANCELLED
        except RemoteUnreachable as error:
            logger.error("Network disk unreachable: rip abandoned.")
            _fail(services, device, str(error), log_file, config_path)
            return EXIT_FAILED
        except DiscVanished as error:  # the DVD remount will start grinrip again
            logger.warning("The DVD disappeared during the scan (%s): stopping silently.", error)
            return EXIT_OK
        except (ConfigError, ScanError, EncodeError) as error:
            logger.error("Failure: %s", error)
            fixable = config_path if isinstance(error, ConfigError) else None  # "Edit configuration" button
            _fail(services, device, _("The rip failed: {error}").format(error=error), log_file, fixable)
            return EXIT_FAILED
        except Exception:
            logger.exception("Unexpected error")
            _fail(services, device, _("The rip failed: unexpected error."), log_file)
            return EXIT_FAILED


def _rip(mount_point: Path, device: str | None, config_path: Path, services: Services,
         excerpt_seconds: int | None, log_dir: Path) -> int:
    config = load_config(config_path)
    name = services.drive.disc_name(mount_point, device)
    if recently_refused(log_dir, name, services.clock()):
        logger.info("DVD \"%s\" refused recently (disc remounted by the system): stopping.", name)
        return EXIT_CANCELLED
    scan = scan_present_disc(mount_point, services.handbrake, services.drive)
    titles = select_titles(scan, config.episode_min_minutes)
    logger.info("DVD \"%s\": titles %s chosen.", name, [t.index for t in titles])
    if config.transfer.enabled:
        _check_remote(config, config_path, services)
    match = services.movie_database.find_original_language(name, config.tmdb_api_key,
                                                          candidate_languages(titles[0].audio), config.dub_language)
    logger.info("TMDb: %s", f"{match.title}, {match.year} (original language {match.original_language})"
                if match else "no result")
    answer = services.ui.ask_rip(name, proposed_name(match, name), config.dialog_timeout, len(titles))
    if answer is None:
        logger.info("Rip refused by the user.")
        remember_refusal(log_dir, name, services.clock())
        return EXIT_CANCELLED
    film_name = clean_name(answer) or clean_name(name) or "DVD"
    jobs = plan_jobs(titles, film_name, match.original_language if match else None, config)
    for job in jobs:
        logger.info("Planned encoding: %s", describe_job(job))
    encode_jobs(mount_point, film_name, jobs, config, excerpt_seconds, log_dir, services)
    if device is not None:
        _eject(services, device)
    outputs = [job.output for job in jobs]
    copied = config.transfer.enabled and copy_all(outputs, config, log_dir, services.ui, services.network_copy)
    if config.open_destination:
        open_destination(config, copied, services.file_manager)
    return EXIT_FAILED if config.transfer.enabled and not copied else EXIT_OK


def _check_remote(config: Config, config_path: Path, services: Services) -> None:
    """Check, before the rip question, that the planned copy will be possible."""
    try:
        services.network_copy.check(config.transfer)
    except TransferError as error:
        logger.error("Network disk check: %s", error)
        raise RemoteUnreachable(_(
            "The DVD was not ripped: the copy to the network disk is enabled, but {error}\n\n"
            "To rip this DVD, with \"Edit configuration\" (Network copy tab)\n"
            "or in the [transfer] section of {config_path}:\n"
            "• either disable the copy: enabled = no;\n"
            "• or fix host, port and remote_path, then check the SSH key.\n"
            "Then insert the DVD again."
        ).format(error=error, config_path=config_path)) from error
    logger.info("Network disk reachable: %s:%s", config.transfer.host, config.transfer.remote_path)


def _fail(services: Services, device: str | None, message: str, log_file: Path,
          config_path: Path | None = None) -> None:
    """Eject the DVD and explain the failure; with `config_path`, offer to open the configuration editor."""
    ejected = device is not None and _eject(services, device)
    text = (_("{message}\n\nThe DVD has been ejected.\nDetails: {log}") if ejected
            else _("{message}\n\nDetails: {log}"))
    services.ui.show_error(text.format(message=message, log=log_file), config_path)


def _eject(services: Services, device: str) -> bool:
    if services.drive.eject(device):
        logger.info("DVD ejected.")
        return True
    logger.warning("Ejection failed: %s", device)
    return False
