"""The real HandBrakeCLI (HandBrake interface of services.py): brings together the scan, the preset,
the search for forced subtitles and the encoding, each in its own module."""

from collections.abc import Callable
from pathlib import Path

from grinrip.disc.scan import ScanResult, scan_disc
from grinrip.encoding.encode import ProgressCallback, encode_to
from grinrip.encoding.forced_search import SearchProgress, search_forced
from grinrip.encoding.preset import prepare_preset
from grinrip.tracks.subtitles import ForcedTrack


class HandBrakeCli:
    def scan(self, mount_point: Path, cancelled: Callable[[], bool]) -> ScanResult:
        return scan_disc(mount_point, cancelled)

    def prepare_preset(self, preset: str, path: Path) -> list[str]:
        return prepare_preset(preset, path)

    def search_forced(self, command: list[str], output: Path, log_path: Path,
                      on_progress: SearchProgress) -> ForcedTrack | None:
        return search_forced(command, output, log_path, on_progress)

    def encode(self, command_for: Callable[[Path], list[str]], final_path: Path,
               on_progress: ProgressCallback, log_path: Path) -> None:
        encode_to(command_for, final_path, on_progress, log_path)
