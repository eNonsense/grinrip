"""Rip question: Yes and No buttons, countdown, text field for the name of the file (dialogs.py: the other windows)."""

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Any

from grinrip.i18n import _, ngettext
from grinrip.ui.dialogs import bring_forward, load_gtk, run_dialog
from grinrip.ui.notification import QuestionNotification, SessionNotifications, is_wanted
from grinrip.ui.title_bar import ICON_PATH, add_header, icon_pixbuf

logger = logging.getLogger("grinrip")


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


def ask_with_countdown(title: str, text: str, timeout: int, field_label: str = "",
                       choices: tuple[str, ...] = ()) -> Reply:
    """Question with Yes and No buttons and a countdown of `timeout` seconds; closing counts as "No".

    With `field_label`, an editable drop-down list goes with it, showing the first of `choices`:
    the user picks another one or types a text. Touching it stops the countdown, so that
    the rip does not start while the user is choosing.
    Under Wayland, a desktop notification goes with it (notification.py): its buttons answer too.
    """
    gtk = load_gtk()
    if gtk is None:
        return Reply(Answer.UNAVAILABLE, choices[0] if choices else "")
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
    combo = _add_field(Gtk, dialog, field_label, choices) if field_label else None
    countdown = Gtk.Label(label=countdown_text(timeout))
    bar = Gtk.ProgressBar(fraction=1.0)
    dialog.get_message_area().pack_start(countdown, False, False, 0)
    dialog.get_message_area().pack_start(bar, False, False, 6)

    state = {"remaining": timeout, "timed_out": False, "counting": True, "text": choices[0] if choices else ""}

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

    def stop_countdown(*_args: Any) -> None:
        if state["counting"]:
            state["counting"] = False
            GLib.source_remove(timer)
            countdown.set_text(_("Countdown stopped: the rip starts when you answer."))
            bar.hide()

    if combo is not None:  # opening the list, choosing in it or typing stops the countdown
        combo.connect("notify::popup-shown", stop_countdown)
        combo.connect("changed", stop_countdown)
        dialog.connect("response", lambda _dialog, _response: state.update(text=combo.get_child().get_text()))
    # In the log, whether the window gets the keyboard focus: under Wayland, the
    # desktop may open it without (docs/detection-behaviour.md).
    dialog.connect("notify::is-active", lambda window, _spec:
                   logger.info("Rip question: window %s.", "active" if window.is_active() else "inactive"))
    display = type(dialog.get_display()).__gtype__.name
    logger.info("Rip question shown (%s).", display)
    notification = QuestionNotification(SessionNotifications)
    if is_wanted(display):
        notification.show(title, f"{text}\n{countdown_text(timeout)}", ICON_PATH,
                          on_answer=lambda rip: dialog.response(Gtk.ResponseType.YES if rip else Gtk.ResponseType.NO),
                          on_show=lambda token: bring_forward(dialog, token))
    response = run_dialog(Gtk, dialog)
    notification.close()
    if state["timed_out"]:
        reply = Reply(Answer.TIMEOUT, state["text"])
    else:
        if state["counting"]:
            GLib.source_remove(timer)
        reply = Reply(Answer.YES if response == Gtk.ResponseType.YES else Answer.NO, state["text"])
    logger.info("Rip question answered: %s.", reply.answer.value)
    return reply


def _add_field(Gtk: Any, dialog: Any, label: str, choices: tuple[str, ...]) -> Any:
    """Editable drop-down list under the question; Enter in its text field answers "Yes"."""
    combo = Gtk.ComboBoxText.new_with_entry()
    for choice in choices:
        combo.append_text(choice)
    combo.set_active(0)
    entry = combo.get_child()
    entry.set_activates_default(True)
    entry.set_width_chars(40)
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    row.pack_start(Gtk.Label(label=label), False, False, 0)
    row.pack_start(combo, True, True, 0)
    dialog.get_message_area().pack_start(row, False, False, 6)
    return combo
