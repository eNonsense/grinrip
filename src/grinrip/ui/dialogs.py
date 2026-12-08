"""GTK windows shown by grinrip itself: rip question with countdown, error message.

The whole interface is in GTK (PyGObject, installed by default on Linux Mint;
exception to the "standard library only" rule, see CLAUDE.md).
The progress window runs in a separate process: progress_window.py.
"""

from enum import Enum
from pathlib import Path
from typing import Any

from grinrip.i18n import _, ngettext

ICON_PATH = Path(__file__).with_name("grinrip.svg")
ICON_SIZES = (16, 24, 32, 48, 64, 128)


class ErrorChoice(Enum):
    CLOSE = "close"
    ACTION = "action button"
    UNAVAILABLE = "window cannot be shown"


class Answer(Enum):
    YES = "yes"
    NO = "no"
    TIMEOUT = "timeout"
    UNAVAILABLE = "window cannot be shown"


def countdown_text(remaining: int) -> str:
    return ngettext("Without an answer, the rip starts in {count} second.",
                    "Without an answer, the rip starts in {count} seconds.", remaining).format(count=remaining)


def load_gtk() -> tuple[Any, Any] | None:
    """Returns (Gtk, GLib), or None without GTK or without a graphical display."""
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GLib, Gtk
    except (ImportError, ValueError):
        return None
    if not Gtk.init_check([])[0]:
        return None
    set_default_icon(Gtk, GLib)
    return Gtk, GLib


def set_default_icon(Gtk: Any, GLib: Any) -> None:
    """Gives the Grinrip icon to every window; without a readable icon, keeps the theme's.

    The icon is loaded in small sizes: a 512 px image is ignored without an error.
    """
    try:
        Gtk.Window.set_default_icon_list([icon_pixbuf(size) for size in ICON_SIZES])
    except GLib.Error:
        pass


def icon_pixbuf(size: int) -> Any:
    """The Grinrip icon as an image of `size` pixels square; raises GLib.Error if it is unreadable."""
    from gi.repository import GdkPixbuf

    return GdkPixbuf.Pixbuf.new_from_file_at_size(str(ICON_PATH), size, size)


def add_header(Gtk: Any, GLib: Any, window: Any, title: str) -> None:
    """Title bar drawn by GTK, with the Grinrip icon left of the title."""
    header = Gtk.HeaderBar(title=title, show_close_button=True)
    try:
        header.pack_start(Gtk.Image.new_from_pixbuf(icon_pixbuf(24)))
    except GLib.Error:
        pass
    window.set_titlebar(header)


def ask_with_countdown(title: str, text: str, timeout: int) -> Answer:
    """Question with Yes and No buttons and a countdown of `timeout` seconds; closing counts as "No"."""
    gtk = load_gtk()
    if gtk is None:
        return Answer.UNAVAILABLE
    Gtk, GLib = gtk
    dialog = Gtk.MessageDialog(message_type=Gtk.MessageType.QUESTION, text=text)
    add_header(Gtk, GLib, dialog, title)
    try:
        dialog.set_image(Gtk.Image.new_from_pixbuf(icon_pixbuf(64)))  # instead of the "?"
    except GLib.Error:
        pass
    dialog.add_buttons(_("No"), Gtk.ResponseType.NO, _("Yes"), Gtk.ResponseType.YES)
    dialog.set_default_response(Gtk.ResponseType.YES)
    dialog.set_keep_above(True)
    countdown = Gtk.Label(label=countdown_text(timeout))
    bar = Gtk.ProgressBar(fraction=1.0)
    dialog.get_message_area().pack_start(countdown, False, False, 0)
    dialog.get_message_area().pack_start(bar, False, False, 6)

    state = {"remaining": timeout, "timed_out": False}

    def tick() -> bool:
        state["remaining"] -= 1
        if state["remaining"] <= 0:
            state["timed_out"] = True
            dialog.response(Gtk.ResponseType.YES)
            return False  # stops the timer
        countdown.set_text(countdown_text(state["remaining"]))
        bar.set_fraction(state["remaining"] / timeout)
        return True

    timer = GLib.timeout_add_seconds(1, tick)
    response = _run(Gtk, dialog)
    if not state["timed_out"]:
        GLib.source_remove(timer)
        return Answer.YES if response == Gtk.ResponseType.YES else Answer.NO
    return Answer.TIMEOUT


def show_error_dialog(title: str, message: str, action: str | None = None) -> ErrorChoice:
    """Error message with a "Close" button and, if `action` is given, a button with that text."""
    gtk = load_gtk()
    if gtk is None:
        return ErrorChoice.UNAVAILABLE
    Gtk, GLib = gtk
    dialog = Gtk.MessageDialog(message_type=Gtk.MessageType.ERROR, text=message)
    add_header(Gtk, GLib, dialog, title)
    if action:
        dialog.add_button(action, Gtk.ResponseType.APPLY)
    dialog.add_button(_("Close"), Gtk.ResponseType.CLOSE)
    dialog.set_default_response(Gtk.ResponseType.CLOSE)
    dialog.set_keep_above(True)
    response = _run(Gtk, dialog)
    return ErrorChoice.ACTION if response == Gtk.ResponseType.APPLY else ErrorChoice.CLOSE


def _run(Gtk: Any, dialog: Any) -> Any:
    """Shows the window until the answer, then makes it disappear from the screen."""
    dialog.show_all()
    response = dialog.run()
    dialog.destroy()
    while Gtk.events_pending():
        Gtk.main_iteration()
    return response
