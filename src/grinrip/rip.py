"""Rip command: the complete scenario, from DVD insertion to its ejection.

Video DVD? → preparation (a window with an animated disc): scan, check of the
network disk if the copy is enabled, TMDb (title, year, original language) →
rip question, with the file name → encoding of each title → ejection → copy to
the network disk → opening of the films folder (these last two steps if
enabled). On failure: ejection and error message; a copy failure leaves the
film on the local disk. On "No", "Ignore" during the preparation, or
cancellation during encoding: stop without ejection or message. A DVD that the
drive reloads (unmounted then remounted) asks nothing again after a "No" or an
"Ignore" (see refusals.py) and causes no error if it disappears during the scan;
a DVD ripped but not ejected is not ripped again (see unejected.py).
Started from the desktop ("Rip with grinrip" in the window of Nemo or Caja,
or the desktop's automatic start: `from_desktop`), it says so when the disc is
not a video DVD, instead of stopping silently. The two memories still apply:
the desktop starts grinrip again when it mounts the DVD again.

The external tools (drive, HandBrakeCLI, windows, copy, TMDb…) come through
`services` (see services.py): the scenario never calls them directly.
"""

import logging
from pathlib import Path

from grinrip.config.settings import Config, ConfigError, load_config
from grinrip.delivery.finish import copy_all, open_destination
from grinrip.delivery.remote_check import RemoteUnreachable, check_remote
from grinrip.disc.checked_scan import DiscVanished, scan_present_disc
from grinrip.disc.ejection import eject_disc, report_failure, report_removed_disc
from grinrip.disc.refusals import remember_refusal
from grinrip.disc.remembered import Remembered, remembered_disc
from grinrip.disc.scan import ScanError, Title
from grinrip.disc.scan_runner import ScanCancelled
from grinrip.disc.titles import select_titles
from grinrip.disc.unejected import remember_unejected
from grinrip.encoding.encode import EncodeCancelled, EncodeError
from grinrip.encoding.jobs import RipJob, describe_job, plan_jobs
from grinrip.encoding.naming import clean_name, proposed_name
from grinrip.encoding.run_jobs import encode_jobs
from grinrip.i18n import _
from grinrip.services import Preparation, Services
from grinrip.system.logs import close_logging, default_log_dir, setup_logging, single_instance
from grinrip.tracks.language import candidate_languages
from grinrip.tracks.tmdb import TmdbMatch

logger = logging.getLogger("grinrip")

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_CANCELLED = 2


def run_rip(mount_point: Path, config_path: Path, services: Services, excerpt_seconds: int | None = None,
            log_dir: Path | None = None, console: bool = True, from_desktop: bool = False) -> int:
    log_dir = log_dir or default_log_dir()
    log_file = setup_logging(log_dir, console)
    logger.info("Started%s: %s", " from the desktop" if from_desktop else "", mount_point)
    try:
        return _run_locked(mount_point, config_path, services, excerpt_seconds, log_dir, log_file, from_desktop)
    finally:
        close_logging()


def _run_locked(mount_point: Path, config_path: Path, services: Services, excerpt_seconds: int | None,
                log_dir: Path, log_file: Path, from_desktop: bool) -> int:
    with single_instance(log_dir) as alone:
        if not alone:
            logger.warning("A rip is already running: stopping.")
            return EXIT_OK
        if not services.drive.is_video_dvd(mount_point):
            logger.info("Not a video DVD (no VIDEO_TS folder): stopping.")
            if from_desktop:
                services.ui.show_error(_("{disc} is not a video DVD: there is nothing to rip.").format(
                    disc=mount_point.name or mount_point))
            return EXIT_OK
        device = services.drive.find_device(mount_point)
        try:
            return _rip(mount_point, device, config_path, services, excerpt_seconds, log_dir)
        except EncodeCancelled:
            logger.info("Encoding cancelled by the user.")
            return EXIT_CANCELLED
        except RemoteUnreachable as error:
            logger.error("Network disk unreachable: rip abandoned.")
            report_failure(services.ui, services.drive, device, str(error), log_file, config_path)
            return EXIT_FAILED
        except DiscVanished as error:  # the DVD remount will start grinrip again
            logger.warning("The DVD disappeared during the scan (%s): stopping silently.", error)
            return EXIT_OK
        except (ConfigError, ScanError, EncodeError) as error:
            if isinstance(error, EncodeError) and not services.drive.is_video_dvd(mount_point):
                logger.error("Failure, the DVD was removed from the drive: %s", error)
                report_removed_disc(services.ui, log_file)
                return EXIT_FAILED
            logger.error("Failure: %s", error)
            fixable = config_path if isinstance(error, ConfigError) else None  # "Edit configuration" button
            message = _("The rip failed: {error}").format(error=error)
            report_failure(services.ui, services.drive, device, message, log_file, fixable)
            return EXIT_FAILED
        except Exception:
            logger.exception("Unexpected error")
            report_failure(services.ui, services.drive, device, _("The rip failed: unexpected error."), log_file)
            return EXIT_FAILED


def _rip(mount_point: Path, device: str | None, config_path: Path, services: Services,
         excerpt_seconds: int | None, log_dir: Path) -> int:
    config = load_config(config_path)
    name = services.drive.disc_name(mount_point, device)
    remembered = remembered_disc(name, device, services, log_dir)
    if remembered is not None:
        return EXIT_OK if remembered is Remembered.RIPPED else EXIT_CANCELLED
    with services.ui.preparing(_("Preparing the DVD {disc}…").format(disc=name)) as window:
        prepared = _prepare(mount_point, name, config, config_path, services, window)
    if prepared is None:
        logger.info("Rip ignored by the user during the preparation of the DVD.")
        remember_refusal(log_dir, name, services.clock())
        return EXIT_CANCELLED
    titles, match = prepared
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
    if device is not None and not eject_disc(services.drive, device):
        remember_unejected(log_dir, name, services.clock())
    outputs = [job.output for job in jobs]
    copied = config.transfer.enabled and copy_all(outputs, config, log_dir, services.ui, services.network_copy)
    if config.open_destination:
        open_destination(config, copied, services.file_manager)
    return EXIT_FAILED if config.transfer.enabled and not copied else EXIT_OK


def _prepare(mount_point: Path, name: str, config: Config, config_path: Path, services: Services,
             window: Preparation) -> tuple[list[Title], TmdbMatch | None] | None:
    """Scan, network disk check and TMDb search, in the preparation window; None after "Ignore"."""
    window.show_step(_("Reading the DVD…"))
    try:
        scan = scan_present_disc(mount_point, services.handbrake, services.drive, lambda: window.cancelled)
    except ScanCancelled:
        return None
    titles = select_titles(scan, config.episode_min_minutes)
    logger.info("DVD \"%s\": titles %s chosen.", name, [t.index for t in titles])
    if config.transfer.enabled and not window.cancelled:
        window.show_step(_("Checking the network disk…"))
        check_remote(config, config_path, services.network_copy)
    if window.cancelled:
        return None
    window.show_step(_("Searching for the film on TMDb…"))
    match = services.movie_database.find_original_language(name, config.tmdb_api_key,
                                                          candidate_languages(titles[0].audio), config.dub_language)
    logger.info("TMDb: %s", f"{match.title}, {match.year} (original language {match.original_language})"
                if match else "no result")
    return None if window.cancelled else (titles, match)
