"""Graphical interface of grinrip, entirely in GTK: rip question, progress, error.

The rip scenario only calls it through GtkInterface (UserInterface interface of services.py)."""

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import IO, Protocol

from grinrip.i18n import N_, _, ngettext
from grinrip.system.desktop import open_config_editor
from grinrip.ui.dialogs import Answer, ErrorChoice, ask_with_countdown, show_error_dialog

TITLE = "Grinrip"
PROGRESS_SCRIPT = Path(__file__).with_name("progress_window.py")
PROGRESS_CANCELLED = 3  # exit code of progress_window.py after "Cancel"


def ask_rip(disc_name: str, timeout: int, episodes: int = 1,
            ask: Callable[[str, str, int], Answer] = ask_with_countdown) -> bool:
    """Asks whether to rip the DVD, with a countdown (and the number of episodes of a series).

    Only an explicit "No" (or closing the window) refuses: without an answer
    within the timeout, or if the window cannot be shown, the rip starts.
    """
    if episodes > 1:
        text = ngettext("A video DVD was inserted: {disc}\nSeries DVD: {count} episode.\n\nDo you want to rip it?",
                        "A video DVD was inserted: {disc}\nSeries DVD: {count} episodes.\n\nDo you want to rip it?",
                        episodes).format(disc=disc_name, count=episodes)
    else:
        text = _("A video DVD was inserted: {disc}\n\nDo you want to rip it?").format(disc=disc_name)
    return ask(TITLE, text, timeout) != Answer.NO


EDIT_CONFIG = N_("Edit configuration")  # button of the error message


def show_error(message: str, config_path: Path | None = None,
               show: Callable[..., ErrorChoice] = show_error_dialog,
               open_editor: Callable[[Path], None] = open_config_editor) -> None:
    """Error message; with `config_path`, a button opens the configuration editor."""
    if config_path is None:
        show(TITLE, message)
    elif show(TITLE, message, _(EDIT_CONFIG)) is ErrorChoice.ACTION:
        open_editor(config_path)


class Process(Protocol):
    stdin: IO[str] | None

    def poll(self) -> int | None: ...
    def terminate(self) -> None: ...
    def wait(self, timeout: float | None = None) -> int: ...


def start_progress_window(args: list[str]) -> Process:
    return subprocess.Popen(args, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)


class ProgressWindow:
    """Progress window (progress_window.py process); to use with "with".

    After a confirmed "Cancel", `cancelled` becomes true: it is up to the caller
    to stop the work in progress. If the window cannot be shown, the work goes
    on without it.
    """

    def __init__(self, text: str, start: Callable[[list[str]], Process] = start_progress_window) -> None:
        self._args = [sys.executable, str(PROGRESS_SCRIPT), TITLE, text]
        self._start = start
        self._process: Process | None = None

    def __enter__(self) -> "ProgressWindow":
        self._process = self._start(self._args)
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    @property
    def cancelled(self) -> bool:
        return self._process is not None and self._process.poll() == PROGRESS_CANCELLED

    def update(self, percent: float, text: str | None = None) -> None:
        """Updates the bar (0 to 100) and, if given, the displayed text (on one line)."""
        if text is not None:
            self._send("# " + " ".join(text.splitlines()))
        self._send(f"{min(100.0, max(0.0, percent)):.1f}")

    def pause_estimate(self, text: str) -> None:
        """Suspends the remaining time estimate (stage whose speed is not representative)."""
        self._send("~ " + " ".join(text.splitlines()))

    def resume_estimate(self) -> None:
        """Resumes the remaining time estimate, computed from now on."""
        self._send("~")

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


class GtkInterface:
    """The GTK windows of the rip (UserInterface interface of services.py)."""

    def ask_rip(self, disc_name: str, timeout: int, episodes: int) -> bool:
        return ask_rip(disc_name, timeout, episodes)

    def show_error(self, message: str, config_path: Path | None = None) -> None:
        show_error(message, config_path)

    def progress(self, text: str) -> ProgressWindow:
        return ProgressWindow(text)
