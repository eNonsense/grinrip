"""Fake implementations of the external tools (interfaces of services.py), for the tests.

Each one records what it is asked and answers what the test has chosen; none
starts a program or shows a window.
"""

from collections.abc import Callable
from pathlib import Path

from grinrip.config.settings import TransferSettings
from grinrip.disc.scan import ScanResult
from grinrip.disc.watcher import OpticalDisc
from grinrip.encoding.encode import EncodeProgress, ProgressCallback
from grinrip.services import StepProgress
from grinrip.tracks.subtitles import ForcedTrack
from grinrip.tracks.tmdb import TmdbMatch


class FakeWindow:
    def __init__(self, text: str) -> None:
        self.text = text
        self.updates: list[tuple[float, str | None]] = []
        self.estimate: list[str] = []
        self.cancelled = False

    def __enter__(self) -> "FakeWindow":
        return self

    def __exit__(self, *exc_info: object) -> None:
        pass

    def update(self, percent: float, text: str | None = None) -> None:
        self.updates.append((percent, text))

    def pause_estimate(self, text: str) -> None:
        self.estimate.append("pause")

    def resume_estimate(self) -> None:
        self.estimate.append("resume")


class FakeUi:
    def __init__(self) -> None:
        self.answer = True
        self.questions: list[tuple[str, int, int]] = []
        self.errors: list[tuple[str, Path | None]] = []
        self.windows: list[FakeWindow] = []

    def ask_rip(self, disc_name: str, timeout: int, episodes: int) -> bool:
        self.questions.append((disc_name, timeout, episodes))
        return self.answer

    def show_error(self, message: str, config_path: Path | None = None) -> None:
        self.errors.append((message, config_path))

    def progress(self, text: str) -> FakeWindow:
        self.windows.append(FakeWindow(text))
        return self.windows[-1]


class FakeDrive:
    def __init__(self, name: str) -> None:
        self.name = name
        self.video_dvd = True
        self.presence: list[bool] = []  # successive answers of is_video_dvd, before `video_dvd`
        self.eject_works = True
        self.ejected: list[str] = []

    def is_video_dvd(self, mount_point: Path) -> bool:
        return self.presence.pop(0) if self.presence else self.video_dvd

    def find_device(self, mount_point: Path) -> str | None:
        return "/dev/sr0"

    def disc_name(self, mount_point: Path, device: str | None) -> str:
        return self.name

    def eject(self, device: str) -> bool:
        self.ejected.append(device)
        return self.eject_works


class FakeHandBrake:
    def __init__(self, scan: ScanResult) -> None:
        self.scan_result = scan
        self.scan_error: Exception | None = None
        self.scans = 0
        self.searches: list[list[str]] = []
        self.forced_found: ForcedTrack | None = None
        self.encode_error: Exception | None = None
        self.progress = [EncodeProgress(50.0)]
        self.commands: list[list[str]] = []  # encoding commands, for the final output file
        self.encoded: list[Path] = []

    def scan(self, mount_point: Path) -> ScanResult:
        self.scans += 1
        if self.scan_error:
            raise self.scan_error
        return self.scan_result

    def prepare_preset(self, preset: str, path: Path) -> list[str]:
        return ["--preset", preset]

    def search_forced(self, command: list[str], output: Path, log_path: Path,
                      on_progress: StepProgress) -> ForcedTrack | None:
        self.searches.append(command)
        on_progress(50.0)
        return self.forced_found

    def encode(self, command_for: Callable[[Path], list[str]], final_path: Path,
               on_progress: ProgressCallback, log_path: Path) -> None:
        self.commands.append(command_for(final_path))
        if self.encode_error:
            raise self.encode_error
        for progress in self.progress:
            on_progress(progress)
        self.encoded.append(final_path)


class FakeNetworkCopy:
    def __init__(self) -> None:
        self.check_error: Exception | None = None
        self.copy_error: Exception | None = None
        self.checks = 0
        self.copied: list[Path] = []
        self.before_copy: Callable[[], None] = lambda: None

    def check(self, settings: TransferSettings) -> None:
        self.checks += 1
        if self.check_error:
            raise self.check_error

    def copy(self, settings: TransferSettings, local: Path, on_progress: StepProgress, log_path: Path) -> None:
        self.before_copy()
        self.copied.append(local)
        if self.copy_error:
            raise self.copy_error


class FakeFileManager:
    def __init__(self) -> None:
        self.opened: list[str] = []
        self.error: OSError | None = None

    def open_folder(self, location: str) -> None:
        if self.error:
            raise self.error
        self.opened.append(location)


class FakeMovieDatabase:
    def __init__(self) -> None:
        self.match: TmdbMatch | None = None
        self.searches: list[str] = []

    def find_original_language(self, disc_name: str, api_key: str,
                               disc_languages: list[str]) -> TmdbMatch | None:
        self.searches.append(disc_name)
        return self.match


class FakeClock:
    def __init__(self, now: float = 1_000_000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


class FakeDiscMonitor:
    """udisks: the test sets `discs`; a mount request is recorded, and only done if `mounts_work`."""

    def __init__(self) -> None:
        self.discs: list[OpticalDisc] = []
        self.mount_requests: list[str] = []
        self.mounts_work = True

    def optical_discs(self) -> list[OpticalDisc]:
        return list(self.discs)

    def mount(self, key: str) -> None:
        self.mount_requests.append(key)
        if self.mounts_work:
            self.discs = [OpticalDisc(d.key, d.device, d.has_filesystem, Path("/media/user") / Path(d.device).name)
                          if d.key == key else d for d in self.discs]


class FakeRipLauncher:
    def __init__(self) -> None:
        self.launched: list[Path] = []
        self.running = False

    def launch(self, mount_point: Path) -> None:
        self.launched.append(mount_point)
        self.running = True

    def is_running(self) -> bool:
        return self.running
