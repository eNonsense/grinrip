"""Graphical interface of grinrip, entirely in GTK: preparation, rip question, progress, error.

The rip scenario only calls it through GtkInterface (UserInterface interface of services.py)."""

from collections.abc import Callable
from pathlib import Path

from grinrip.i18n import N_, _, ngettext
from grinrip.system.desktop import open_config_editor
from grinrip.ui.dialogs import ErrorChoice, show_error_dialog
from grinrip.ui.question import Answer, Reply, ask_with_countdown
from grinrip.ui.window_process import WINDOW_CANCELLED, Process, WindowProcess, one_line, start_window_process

TITLE = "Grinrip"
PROGRESS_SCRIPT = Path(__file__).with_name("progress_window.py")
PREPARATION_SCRIPT = Path(__file__).with_name("preparation_window.py")
PROGRESS_CANCELLED = WINDOW_CANCELLED  # exit code of progress_window.py after "Cancel"


def ask_rip(disc_name: str, film_name: str, timeout: int, episodes: int = 1,
            ask: Callable[..., Reply] = ask_with_countdown) -> str | None:
    """Asks whether to rip the DVD, with a countdown (and the number of episodes of a series).

    The question shows the proposed name of the file (`film_name`, from TMDb) in a drop-down
    list that also offers the volume name; the user can also type another one.
    Return the name to give to the file, or None if refused. Only an explicit "No" (or
    closing the window) refuses: without an answer within the timeout, or if the window
    cannot be shown, the rip starts under the proposed name; an emptied field also keeps it.
    """
    if episodes > 1:
        text = ngettext("A video DVD was inserted: {disc}\nSeries DVD: {count} episode.\n\nDo you want to rip it?",
                        "A video DVD was inserted: {disc}\nSeries DVD: {count} episodes.\n\nDo you want to rip it?",
                        episodes).format(disc=disc_name, count=episodes)
    else:
        text = _("A video DVD was inserted: {disc}\n\nDo you want to rip it?").format(disc=disc_name)
    choices = tuple(dict.fromkeys((film_name, disc_name)))  # once if they are the same
    reply = ask(TITLE, text, timeout, _("File name:"), choices)
    if reply.answer == Answer.NO:
        return None
    return reply.text.strip() or film_name


EDIT_CONFIG = N_("Edit configuration")  # button of the error message


def show_error(message: str, config_path: Path | None = None,
               show: Callable[..., ErrorChoice] = show_error_dialog,
               open_editor: Callable[[Path], None] = open_config_editor) -> None:
    """Error message; with `config_path`, a button opens the configuration editor."""
    if config_path is None:
        show(TITLE, message)
    elif show(TITLE, message, _(EDIT_CONFIG)) is ErrorChoice.ACTION:
        open_editor(config_path)


class ProgressWindow(WindowProcess):
    """Progress window (progress_window.py process); to use with "with"; "Cancel" sets `cancelled`."""

    def __init__(self, text: str, start: Callable[[list[str]], Process] = start_window_process) -> None:
        super().__init__(PROGRESS_SCRIPT, TITLE, text, start)

    def __enter__(self) -> "ProgressWindow":
        super().__enter__()
        return self

    def update(self, percent: float, text: str | None = None) -> None:
        """Updates the bar (0 to 100) and, if given, the displayed text (on one line)."""
        if text is not None:
            self._send("# " + one_line(text))
        self._send(f"{min(100.0, max(0.0, percent)):.1f}")

    def show_remaining(self, text: str) -> None:
        """Shows the remaining time computed by the caller, instead of the window's own estimate."""
        self._send("~ " + one_line(text))


class PreparationWindow(WindowProcess):
    """Window shown while the DVD is prepared (preparation_window.py process): animated disc, step in
    progress, "Ignore" button, which sets `cancelled`."""

    def __init__(self, text: str, start: Callable[[list[str]], Process] = start_window_process) -> None:
        super().__init__(PREPARATION_SCRIPT, TITLE, text, start)

    def __enter__(self) -> "PreparationWindow":
        super().__enter__()
        return self

    def show_step(self, text: str) -> None:
        self._send("# " + one_line(text))


class GtkInterface:
    """The GTK windows of the rip (UserInterface interface of services.py)."""

    def ask_rip(self, disc_name: str, film_name: str, timeout: int, episodes: int) -> str | None:
        return ask_rip(disc_name, film_name, timeout, episodes)

    def show_error(self, message: str, config_path: Path | None = None) -> None:
        show_error(message, config_path)

    def progress(self, text: str) -> ProgressWindow:
        return ProgressWindow(text)

    def preparing(self, text: str) -> PreparationWindow:
        return PreparationWindow(text)
