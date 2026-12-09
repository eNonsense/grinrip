"""Windows shown by a separate GTK process (progress, preparation), driven through its standard input.

A separate process keeps the window responsive (animation, buttons) while
grinrip waits for HandBrakeCLI, TMDb or the copy.
"""

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import IO, Protocol

WINDOW_CANCELLED = 3  # exit code of the window after "Cancel" or "Ignore"


class Process(Protocol):
    stdin: IO[str] | None

    def poll(self) -> int | None: ...
    def terminate(self) -> None: ...
    def wait(self, timeout: float | None = None) -> int: ...


def start_window_process(args: list[str]) -> Process:
    return subprocess.Popen(args, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)


def one_line(text: str) -> str:
    return " ".join(text.splitlines())


class WindowProcess:
    """A window script started with "with"; closed at the end of the block.

    After "Cancel" or "Ignore", `cancelled` becomes true: it is up to the caller
    to stop the work in progress. If the window cannot be shown, the work goes
    on without it.
    """

    def __init__(self, script: Path, title: str, text: str,
                 start: Callable[[list[str]], Process] = start_window_process) -> None:
        self._args = [sys.executable, str(script), title, text]
        self._start = start
        self._process: Process | None = None

    def __enter__(self) -> "WindowProcess":
        self._process = self._start(self._args)
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    @property
    def cancelled(self) -> bool:
        return self._process is not None and self._process.poll() == WINDOW_CANCELLED

    def close(self) -> None:
        """Closes the window's input, which closes it; forces it if it does not respond."""
        if self._process is None:
            return
        if self._process.stdin is not None:
            try:
                self._process.stdin.close()
            except BrokenPipeError:
                pass
        try:
            self._process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self._process.terminate()
            self._process.wait(timeout=5)
        self._process = None

    def _send(self, line: str) -> None:
        if self._process is None or self._process.stdin is None or self._process.poll() is not None:
            return
        try:
            self._process.stdin.write(line + "\n")
            self._process.stdin.flush()
        except BrokenPipeError:
            pass  # window closed in the meantime
