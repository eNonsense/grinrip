"""GTK windows shown by grinrip itself: rip question with countdown, error message.

The whole interface is in GTK (PyGObject, installed by default on Linux Mint;
exception to the "standard library only" rule, see CLAUDE.md).
The progress window runs in a separate process: progress_window.py.
"""

from enum import Enum
from typing import Any

from grinrip.i18n import _, ngettext
from grinrip.ui.notification import QuestionNotification, SessionNotifications, is_wanted
from grinrip.ui.title_bar import ICON_PATH, add_header, icon_pixbuf, set_default_icon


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


def ask_with_countdown(title: str, text: str, timeout: int) -> Answer:
    """Question with Yes and No buttons and a countdown of `timeout` seconds; closing counts as "No".

    Under Wayland, a desktop notification goes with it (notification.py): its buttons answer too.
    """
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
    notification = QuestionNotification(SessionNotifications)
    if is_wanted(type(dialog.get_display()).__gtype__.name):
        notification.show(title, f"{text}\n{countdown_text(timeout)}", ICON_PATH,
                          on_answer=lambda rip: dialog.response(Gtk.ResponseType.YES if rip else Gtk.ResponseType.NO),
                          on_show=lambda token: _bring_forward(dialog, token))
    response = _run(Gtk, dialog)
    notification.close()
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


def _bring_forward(window: Any, activation_token: str | None) -> None:
    """Bring the window forward; under Wayland, the token of the click allows it (xdg-activation)."""
    if activation_token:
        window.set_startup_id(activation_token)
    window.present()


def _run(Gtk: Any, dialog: Any) -> Any:
    """Shows the window until the answer, then makes it disappear from the screen."""
    dialog.show_all()
    response = dialog.run()
    dialog.destroy()
    while Gtk.events_pending():
        Gtk.main_iteration()
    return response
