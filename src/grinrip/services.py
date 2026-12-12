"""The external tools of the rip scenario, described by interfaces.

rip.py and the modules it calls know only these interfaces: cli.py gives them
the real implementations (HandBrakeCLI, GTK, ssh…), the tests give them fake
implementations. Changing a tool or the graphical library therefore only
touches its implementation. The watch command (watcher.py) follows the same
rule for udisks and for the launch of the rips (DiscMonitor, RipLauncher).
"""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from grinrip.config.settings import TransferSettings
from grinrip.disc.ifo import TitleLayout
from grinrip.disc.scan import ScanResult
from grinrip.disc.vob_subtitles import SubtitleUnit
from grinrip.disc.watcher import OpticalDisc
from grinrip.encoding.encode import ProgressCallback
from grinrip.tracks.subtitles import ForcedTrack
from grinrip.tracks.tmdb import TmdbMatch

# Progress from 0 to 100 (search) or from 0 to 1 (copy, reading) → False to interrupt.
StepProgress = Callable[[float], bool]


class Progress(Protocol):
    """Progress window, to be used with "with"."""

    @property
    def cancelled(self) -> bool: ...
    def update(self, percent: float, text: str | None = None) -> None: ...
    def show_remaining(self, text: str) -> None: ...
    def __enter__(self) -> "Progress": ...
    def __exit__(self, *exc_info: object) -> None: ...


class Preparation(Protocol):
    """Window shown while the DVD is prepared (scan, TMDb…), to be used with "with".

    After "Ignore", `cancelled` becomes true: it is up to the caller to stop."""

    @property
    def cancelled(self) -> bool: ...
    def show_step(self, text: str) -> None: ...
    def __enter__(self) -> "Preparation": ...
    def __exit__(self, *exc_info: object) -> None: ...


class UserInterface(Protocol):
    """The rip windows: preparation, rip question, error, progress."""

    def preparing(self, text: str) -> Preparation: ...
    def ask_rip(self, disc_name: str, film_name: str, timeout: int, episodes: int) -> str | None: ...
    def show_error(self, message: str, config_path: Path | None = None) -> None: ...
    def progress(self, text: str) -> Progress: ...


class Drive(Protocol):
    """The drive and the inserted disc."""

    def is_video_dvd(self, mount_point: Path) -> bool: ...
    def find_device(self, mount_point: Path) -> str | None: ...
    def disc_name(self, mount_point: Path, device: str | None) -> str: ...
    def eject(self, device: str) -> bool: ...


class HandBrake(Protocol):
    """HandBrakeCLI: scan, preset, search for forced subtitles, encoding."""

    def scan(self, mount_point: Path, cancelled: Callable[[], bool]) -> ScanResult: ...
    def prepare_preset(self, preset: str, path: Path) -> list[str]: ...
    def search_forced(self, command: list[str], output: Path, log_path: Path,
                      on_progress: StepProgress) -> ForcedTrack | None: ...
    def encode(self, command_for: Callable[[Path], list[str]], final_path: Path,
               on_progress: ProgressCallback, log_path: Path) -> None: ...


class DvdReader(Protocol):
    """Reading of the DVD by grinrip itself (libdvdread): structure of a title, its subtitles."""

    def read_layout(self, mount_point: Path, title: int) -> TitleLayout: ...
    def read_subtitles(self, mount_point: Path, layout: TitleLayout, streams: set[int],
                       stop_after: float | None, on_progress: StepProgress) -> dict[int, list[SubtitleUnit]]: ...


class Muxer(Protocol):
    """mkvmerge: adds the subtitle tracks to the encoded film."""

    def mux(self, command: list[str], log_path: Path) -> None: ...


class NetworkCopy(Protocol):
    """Copy to the network disk (rsync, scp or sftp)."""

    def check(self, settings: TransferSettings) -> None: ...
    def copy(self, settings: TransferSettings, local: Path, on_progress: StepProgress, log_path: Path) -> None: ...


class FileManager(Protocol):
    """Desktop file manager; raises OSError if it cannot be launched."""

    def open_folder(self, location: str) -> None: ...


class MovieDatabase(Protocol):
    """Movie database (TMDb): original language of a film or a series."""

    def find_original_language(self, disc_name: str, api_key: str, disc_languages: list[str],
                               dub_language: str) -> TmdbMatch | None: ...


Clock = Callable[[], float]  # current time, in seconds (time.time)


class DiscMonitor(Protocol):
    """The optical discs in the drives, as the system reports them (udisks), for the watch command."""

    def optical_discs(self) -> list[OpticalDisc]: ...
    def mount(self, key: str) -> None: ...


class RipLauncher(Protocol):
    """Starts the rip of a mounted DVD in a separate process, for the watch command."""

    def launch(self, mount_point: Path) -> None: ...
    def is_running(self) -> bool: ...


class DesktopAutorun(Protocol):
    """Whether the desktop starts grinrip itself for a video DVD (system/autorun.py), for the watch command."""

    def starts_grinrip(self) -> bool: ...


@dataclass(frozen=True)
class Services:
    """All the external tools of the rip, gathered to be passed as one block."""

    ui: UserInterface
    drive: Drive
    handbrake: HandBrake
    dvd: DvdReader
    muxer: Muxer
    network_copy: NetworkCopy
    file_manager: FileManager
    movie_database: MovieDatabase
    clock: Clock
