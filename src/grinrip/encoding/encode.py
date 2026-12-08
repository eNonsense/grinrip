"""Running the encoding with HandBrakeCLI, progress tracking and cancellation."""

import re
import subprocess
from dataclasses import dataclass
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import IO

from grinrip.encoding.naming import partial_path
from grinrip.i18n import _

# Example line: "Encoding: task 1 of 1, 42.17 % (130.2 fps, avg 128.9 fps, ETA 00h03m12s)"
PROGRESS_PATTERN = re.compile(r"Encoding: task (\d+) of (\d+), ([\d.]+) %")



@dataclass(frozen=True)
class EncodeProgress:
    percent: float  # progress of the title's encoding, from 0 to 100


# Receives the progress; returns False to cancel the encoding.
ProgressCallback = Callable[[EncodeProgress], bool]
# Starts HandBrakeCLI: (command, file to write its log to) → process.
Starter = Callable[[list[str], IO[bytes] | None], subprocess.Popen]


class EncodeError(Exception):
    """Encoding failure; the message is meant for the user."""


class EncodeCancelled(Exception):
    """Encoding cancelled by the user."""


def start_handbrake(command: list[str], log: IO[bytes] | None) -> subprocess.Popen:
    return subprocess.Popen(command, stdout=subprocess.PIPE, stderr=log or subprocess.DEVNULL)


def encode_to(
    command_for: Callable[[Path], list[str]],
    final_path: Path,
    on_progress: ProgressCallback,
    log_path: Path | None = None,
    start: Starter = start_handbrake,
) -> None:
    """Encode into NAME.mkv.part, then rename it to NAME.mkv once done.

    `command_for` builds the command for a given output file. On failure or
    cancellation, the temporary file is deleted.
    """
    partial = partial_path(final_path)
    final_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        _run(command_for(partial), on_progress, log_path, start)
        if not partial.exists() or partial.stat().st_size == 0:
            raise EncodeError(_("HandBrakeCLI produced no file."))
        partial.rename(final_path)
    finally:
        partial.unlink(missing_ok=True)


def _run(command: list[str], on_progress: ProgressCallback, log_path: Path | None, start: Starter) -> None:
    log = log_path.open("ab") if log_path else None
    try:
        process = start(command, log)
        assert process.stdout is not None
        for progress in progress_values(process.stdout):
            if not on_progress(progress):
                process.terminate()
                process.wait()
                raise EncodeCancelled()
        code = process.wait()
    finally:
        if log:
            log.close()
    if code != 0:
        raise EncodeError(_("HandBrakeCLI failed (code {code}).").format(code=code))


def progress_values(stream: IO[bytes]) -> Iterator[EncodeProgress]:
    """Progress of the title; with several tasks (task 1 of 2…), scaled to the whole title."""
    for task, count, percent in raw_progress(stream):
        yield EncodeProgress(((task - 1) + percent / 100) / count * 100)


def raw_progress(stream: IO[bytes]) -> Iterator[tuple[int, int, float]]:
    """(task, number of tasks, percentage of the task), read from the output of HandBrakeCLI.

    HandBrake rewrites its progress line with "\\r"; the lines are therefore
    split on "\\r" as well as on "\\n".
    """
    pending = ""
    for chunk in iter(lambda: stream.read1(4096), b""):  # type: ignore[attr-defined]
        pending += chunk.decode("utf-8", errors="replace")
        *lines, pending = re.split(r"[\r\n]", pending)
        for line in lines:
            match = PROGRESS_PATTERN.search(line)
            if match:
                yield int(match[1]), int(match[2]), float(match[3])
