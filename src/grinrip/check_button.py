"""Bouton « Tester » de l'éditeur de configuration, avec son résultat affiché à côté.

Le test tourne dans un fil à part pour que la fenêtre reste réactive ; son
résultat revient dans le fil de l'interface par GLib.idle_add.
"""

import threading
from collections.abc import Callable
from html import escape
from typing import Any

from grinrip.config_checks import CheckResult

# Appelée dans le fil de l'interface (lecture des champs), elle renvoie le test à lancer hors de ce fil.
CheckFactory = Callable[[], Callable[[], CheckResult]]


class CheckButton:
    def __init__(self, Gtk: Any, GLib: Any, label: str, make_check: CheckFactory) -> None:
        self.GLib = GLib
        self.make_check = make_check
        self.button = Gtk.Button(label=label, halign=Gtk.Align.START)
        self.button.connect("clicked", lambda _button: self.start())
        self.result = Gtk.Label(xalign=0, wrap=True, max_width_chars=60, selectable=True)
        self.widget = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=6)
        self.widget.pack_start(self.button, False, False, 0)
        self.widget.pack_start(self.result, False, False, 0)
        self.thread: threading.Thread | None = None

    def start(self) -> None:
        check = self.make_check()
        self.button.set_sensitive(False)
        self.result.set_text("Test en cours…")
        self.thread = threading.Thread(target=lambda: self.GLib.idle_add(self.show, check()), daemon=True)
        self.thread.start()

    def show(self, result: CheckResult) -> bool:
        sign, color = ("✔", "#5fb85f") if result.ok else ("✖", "#e05d5d")
        self.result.set_markup(f'<span foreground="{color}">{sign}</span> {escape(result.message)}')
        self.button.set_sensitive(True)
        return False  # appel unique
