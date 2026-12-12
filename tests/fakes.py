"""Fake implementations of the external tools (interfaces of services.py), for the tests.

Each one records what it is asked and answers what the test has chosen; none
starts a program or shows a window.
"""

from collections.abc import Callable
from pathlib import Path

from grinrip.config.settings import TransferSettings
from grinrip.disc.ifo import Cell, TitleLayout
from grinrip.disc.scan import ScanResult
from grinrip.disc.scan_runner import ScanCancelled
from grinrip.disc.vob_subtitles import SubtitleUnit
from grinrip.disc.watcher import OpticalDisc
from grinrip.encoding.encode import EncodeProgress, ProgressCallback
from grinrip.services import StepProgress
from grinrip.tracks.subtitles import ForcedTrack
from grinrip.tracks.tmdb import TmdbMatch


class FakeWindow:
    def __init__(self, text: str) -> None:
        self.text = text
        self.updates: list[tuple[float, str | None]] = []
        self.remaining: list[str] = []
        self.cancelled = False

    def __enter__(self) -> "FakeWindow":
        return self

    def __exit__(self, *exc_info: object) -> None:
        pass

    def update(self, percent: float, text: str | None = None) -> None:
        self.updates.append((percent, text))

    def show_remaining(self, text: str) -> None:
        self.remaining.append(text)


class FakePreparation:
    """Preparation window: "Ignore" is clicked when the step `ignore_at` is shown."""

    def __init__(self, text: str, events: list[str], ignore_at: str | None) -> None:
        self.text = text
        self.steps: list[str] = []
        self.cancelled = False
        self._events = events
        self._ignore_at = ignore_at

    def __enter__(self) -> "FakePreparation":
        self._events.append("preparation shown")
        return self

    def __exit__(self, *exc_info: object) -> None:
        self._events.append("preparation closed")

    def show_step(self, text: str) -> None:
        self.steps.append(text)
        self.cancelled = self.cancelled or text == self._ignore_at


class FakeUi:
    def __init__(self) -> None:
        self.events: list[str] = []  # order of the windows
        self.preparations: list[FakePreparation] = []
        self.ignore_at: str | None = None  # step of the preparation where "Ignore" is clicked
        self.answer = True
        self.film_name: str | None = None  # name typed by the user; None: the proposed one is kept
        self.questions: list[tuple[str, str, int, int]] = []
        self.errors: list[tuple[str, Path | None]] = []
        self.windows: list[FakeWindow] = []

    def preparing(self, text: str) -> FakePreparation:
        self.preparations.append(FakePreparation(text, self.events, self.ignore_at))
        return self.preparations[-1]

    def ask_rip(self, disc_name: str, film_name: str, timeout: int, episodes: int) -> str | None:
        self.events.append("question")
        self.questions.append((disc_name, film_name, timeout, episodes))
        if not self.answer:
            return None
        return self.film_name or film_name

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

    def scan(self, mount_point: Path, cancelled: Callable[[], bool]) -> ScanResult:
        if cancelled():  # "Ignore" during the scan
            raise ScanCancelled()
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
        final_path.parent.mkdir(parents=True, exist_ok=True)
        final_path.write_bytes(b"video")
        self.encoded.append(final_path)


def subtitle_unit(forced: bool = False) -> bytes:
    """Smallest DVD subtitle unit: size, offset of its control sequence, then (start of display, end)."""
    return b"\x00\x0a\x00\x04" + b"\x00\x00\x00\x04" + (b"\x00" if forced else b"\x01") + b"\xff"


class FakeDvdReader:
    """The DVD read by grinrip: every HandBrake track N is DVD stream N - 1; one unit per stream by default."""

    def __init__(self) -> None:
        self.layout = TitleLayout(vts=1, cells=(Cell(1, 1, 0.0, 0, 999),), duration=3600.0, palette=(0,) * 16,
                                  height=576, subtitle_streams=tuple(range(32)))
        self.units: dict[int, list[SubtitleUnit]] = {}
        self.read_error: Exception | None = None
        self.reads: list[set[int]] = []

    def read_layout(self, mount_point: Path, title: int) -> TitleLayout:
        return self.layout

    def read_subtitles(self, mount_point: Path, layout: TitleLayout, streams: set[int],
                       stop_after: float | None, on_progress: StepProgress) -> dict[int, list[SubtitleUnit]]:
        self.reads.append(streams)
        if self.read_error:
            raise self.read_error
        on_progress(0.5)
        return {stream: self.units.get(stream, [SubtitleUnit(1.0, subtitle_unit())]) for stream in streams}


class FakeMuxer:
    """mkvmerge: records the commands and writes the output file."""

    def __init__(self) -> None:
        self.commands: list[list[str]] = []
        self.error: Exception | None = None

    def mux(self, command: list[str], log_path: Path) -> None:
        self.commands.append(command)
        if self.error:
            raise self.error
        Path(command[command.index("--output") + 1]).write_bytes(b"film")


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

    def find_original_language(self, disc_name: str, api_key: str, disc_languages: list[str],
                               dub_language: str) -> TmdbMatch | None:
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


class FakeDesktopAutorun:
    """The desktop starts grinrip itself for video DVDs when `starts` is true."""

    def __init__(self, starts: bool = False) -> None:
        self.starts = starts

    def starts_grinrip(self) -> bool:
        return self.starts
