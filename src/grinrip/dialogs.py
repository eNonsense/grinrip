"""Fenêtres GTK affichées par grinrip lui-même : question avec décompte, message d'erreur.

Toute l'interface est en GTK (PyGObject, installé par défaut sur Linux Mint ;
exception à la règle « bibliothèque standard uniquement », voir CLAUDE.md).
La fenêtre de progression tourne dans un processus à part : progress_window.py.
"""

from enum import Enum
from pathlib import Path
from typing import Any

ICON_PATH = Path(__file__).with_name("grinrip.svg")
ICON_SIZES = (16, 24, 32, 48, 64, 128)


class ErrorChoice(Enum):
    CLOSE = "fermer"
    ACTION = "bouton d'action"
    UNAVAILABLE = "fenêtre impossible à afficher"


class Answer(Enum):
    YES = "oui"
    NO = "non"
    TIMEOUT = "délai écoulé"
    UNAVAILABLE = "fenêtre impossible à afficher"


def countdown_text(remaining: int) -> str:
    unit = "seconde" if remaining <= 1 else "secondes"
    return f"Sans réponse, le rip démarre dans {remaining} {unit}."


def load_gtk() -> tuple[Any, Any] | None:
    """Renvoie (Gtk, GLib), ou None sans GTK ou sans affichage graphique."""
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
    """Donne l'icône de Grinrip à toutes les fenêtres ; sans icône lisible, garde celle du thème.

    L'icône est chargée en petites tailles : une image de 512 px est ignorée sans erreur.
    """
    try:
        Gtk.Window.set_default_icon_list([icon_pixbuf(size) for size in ICON_SIZES])
    except GLib.Error:
        pass


def icon_pixbuf(size: int) -> Any:
    """L'icône de Grinrip en image de `size` pixels de côté ; lève GLib.Error si elle est illisible."""
    from gi.repository import GdkPixbuf

    return GdkPixbuf.Pixbuf.new_from_file_at_size(str(ICON_PATH), size, size)


def add_header(Gtk: Any, GLib: Any, window: Any, title: str) -> None:
    """Barre de titre dessinée par GTK, avec l'icône de Grinrip à gauche du titre."""
    header = Gtk.HeaderBar(title=title, show_close_button=True)
    try:
        header.pack_start(Gtk.Image.new_from_pixbuf(icon_pixbuf(24)))
    except GLib.Error:
        pass
    window.set_titlebar(header)


def ask_with_countdown(title: str, text: str, timeout: int) -> Answer:
    """Question avec les boutons Oui et Non et un décompte de `timeout` secondes ; fermer vaut « Non »."""
    gtk = load_gtk()
    if gtk is None:
        return Answer.UNAVAILABLE
    Gtk, GLib = gtk
    dialog = Gtk.MessageDialog(message_type=Gtk.MessageType.QUESTION, text=text)
    add_header(Gtk, GLib, dialog, title)
    try:
        dialog.set_image(Gtk.Image.new_from_pixbuf(icon_pixbuf(64)))  # à la place du « ? »
    except GLib.Error:
        pass
    dialog.add_buttons("Non", Gtk.ResponseType.NO, "Oui", Gtk.ResponseType.YES)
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
            return False  # arrête le minuteur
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
    """Message d'erreur avec un bouton « Fermer » et, si `action` est donné, un bouton portant ce texte."""
    gtk = load_gtk()
    if gtk is None:
        return ErrorChoice.UNAVAILABLE
    Gtk, GLib = gtk
    dialog = Gtk.MessageDialog(message_type=Gtk.MessageType.ERROR, text=message)
    add_header(Gtk, GLib, dialog, title)
    if action:
        dialog.add_button(action, Gtk.ResponseType.APPLY)
    dialog.add_button("Fermer", Gtk.ResponseType.CLOSE)
    dialog.set_default_response(Gtk.ResponseType.CLOSE)
    dialog.set_keep_above(True)
    response = _run(Gtk, dialog)
    return ErrorChoice.ACTION if response == Gtk.ResponseType.APPLY else ErrorChoice.CLOSE


def _run(Gtk: Any, dialog: Any) -> Any:
    """Affiche la fenêtre jusqu'à la réponse, puis la fait disparaître de l'écran."""
    dialog.show_all()
    response = dialog.run()
    dialog.destroy()
    while Gtk.events_pending():
        Gtk.main_iteration()
    return response
