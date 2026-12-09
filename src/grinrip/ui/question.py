"""Rip question: Yes and No buttons, countdown, text field for the name of the file (dialogs.py: the other windows)."""

from dataclasses import dataclass
from enum import Enum
from typing import Any

from grinrip.i18n import _, ngettext
from grinrip.ui.dialogs import bring_forward, load_gtk, run_dialog
from grinrip.ui.notification import QuestionNotification, SessionNotifications, is_wanted
from grinrip.ui.title_bar import ICON_PATH, add_header, icon_pixbuf


class Answer(Enum):
    YES = "yes"
    NO = "no"
    TIMEOUT = "timeout"
    UNAVAILABLE = "window cannot be shown"


@dataclass(frozen=True)
class Reply:
    answer: Answer
    text: str  # content of the field when the window closed; the text given if there is no window


def countdown_text(remaining: int) -> str:
    return ngettext("Without an answer, the rip starts in {count} second.",
                    "Without an answer, the rip starts in {count} seconds.", remaining).format(count=remaining)


def ask_with_countdown(title: str, text: str, timeout: int, field_label: str = "", field_text: str = "") -> Reply:
    """Question with Yes and No buttons and a countdown of `timeout` seconds; closing counts as "No".

    With `field_label`, a text field filled with `field_text` goes with it: typing in it
    stops the countdown, so that the rip does not start while the user is writing.
    Under Wayland, a desktop notification goes with it (notification.py): its buttons answer too.
    """
    gtk = load_gtk()
    if gtk is None:
        return Reply(Answer.UNAVAILABLE, field_text)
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
    entry = _add_field(Gtk, dialog, field_label, field_text) if field_label else None
    countdown = Gtk.Label(label=countdown_text(timeout))
    bar = Gtk.ProgressBar(fraction=1.0)
    dialog.get_message_area().pack_start(countdown, False, False, 0)
    dialog.get_message_area().pack_start(bar, False, False, 6)

    state = {"remaining": timeout, "timed_out": False, "counting": True, "text": field_text}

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

    def stop_countdown(_entry: Any) -> None:
        if state["counting"]:
            state["counting"] = False
            GLib.source_remove(timer)
            countdown.set_text(_("Countdown stopped: the rip starts when you answer."))
            bar.hide()

    if entry is not None:
        entry.connect("changed", stop_countdown)
        dialog.connect("response", lambda _dialog, _response: state.update(text=entry.get_text()))
    notification = QuestionNotification(SessionNotifications)
    if is_wanted(type(dialog.get_display()).__gtype__.name):
        notification.show(title, f"{text}\n{countdown_text(timeout)}", ICON_PATH,
                          on_answer=lambda rip: dialog.response(Gtk.ResponseType.YES if rip else Gtk.ResponseType.NO),
                          on_show=lambda token: bring_forward(dialog, token))
    response = run_dialog(Gtk, dialog)
    notification.close()
    if state["timed_out"]:
        return Reply(Answer.TIMEOUT, state["text"])
    if state["counting"]:
        GLib.source_remove(timer)
    return Reply(Answer.YES if response == Gtk.ResponseType.YES else Answer.NO, state["text"])


def _add_field(Gtk: Any, dialog: Any, label: str, text: str) -> Any:
    """Text field under the question; Enter answers "Yes"."""
    entry = Gtk.Entry(text=text, activates_default=True, width_chars=40)
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    row.pack_start(Gtk.Label(label=label), False, False, 0)
    row.pack_start(entry, True, True, 0)
    dialog.get_message_area().pack_start(row, False, False, 6)
    return entry
