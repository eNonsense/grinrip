"""GTK windows shown by grinrip itself: error message; the rip question is in question.py.

The whole interface is in GTK (PyGObject, installed by default on Linux Mint;
exception to the "standard library only" rule, see CLAUDE.md).
The progress window runs in a separate process: progress_window.py.
"""

from enum import Enum
from typing import Any

from grinrip.i18n import _
from grinrip.ui.title_bar import add_header, set_default_icon


class ErrorChoice(Enum):
    CLOSE = "close"
    ACTION = "action button"
    UNAVAILABLE = "window cannot be shown"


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
    response = run_dialog(Gtk, dialog)
    return ErrorChoice.ACTION if response == Gtk.ResponseType.APPLY else ErrorChoice.CLOSE


def bring_forward(window: Any, activation_token: str | None) -> None:
    """Bring the window forward; under Wayland, the token of the click allows it (xdg-activation)."""
    if activation_token:
        window.set_startup_id(activation_token)
    window.present()


def run_dialog(Gtk: Any, dialog: Any) -> Any:
    """Shows the window until the answer, then makes it disappear from the screen."""
    dialog.show_all()
    response = dialog.run()
    dialog.destroy()
    while Gtk.events_pending():
        Gtk.main_iteration()
    return response
