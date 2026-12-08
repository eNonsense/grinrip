"""Champs GTK de l'éditeur de configuration, un par type de réglage (voir config/fields.py, Kind).

Chaque champ lit et écrit le texte du réglage tel qu'il s'écrit dans le fichier :
la conversion de valeur est faite par config/fields.py.
"""

import os
from collections.abc import Callable
from typing import Any

from grinrip.config.fields import Field, Kind
from grinrip.delivery.network_places import NetworkPlace
from grinrip.tracks.langcodes import known_languages


class FieldWidget:
    """Champ d'un réglage : `widget` à placer dans la fenêtre, texte lu et écrit avec get/set."""

    def __init__(self, Gtk: Any, field: Field) -> None:
        self.Gtk = Gtk
        self.field = field
        self.widget, self._input = self._build()

    def _build(self) -> tuple[Any, Any]:
        Gtk, kind = self.Gtk, self.field.kind
        if kind is Kind.NUMBER:
            spin = Gtk.SpinButton.new_with_range(self.field.minimum, self.field.maximum, 1)
            box = Gtk.Box(spacing=6)
            box.pack_start(spin, False, False, 0)
            box.pack_start(Gtk.Label(label=self.field.unit), False, False, 0)
            return box, spin
        if kind is Kind.SWITCH:
            switch = Gtk.Switch(halign=Gtk.Align.START, valign=Gtk.Align.CENTER)
            return switch, switch
        if kind in (Kind.CHOICE, Kind.LANGUAGE):
            combo = Gtk.ComboBoxText()
            options = known_languages() if kind is Kind.LANGUAGE else [(c, c) for c in self.field.choices]
            for code, name in options:
                combo.append(code, f"{name} ({code})" if kind is Kind.LANGUAGE else name)
            return combo, combo
        entry = Gtk.Entry(hexpand=True, placeholder_text=self.field.placeholder)
        if kind is Kind.SECRET:
            entry.set_visibility(False)
            entry.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY, "view-reveal-symbolic")
            entry.set_icon_tooltip_text(Gtk.EntryIconPosition.SECONDARY, "Afficher ou masquer")
            entry.connect("icon-press", lambda *_: entry.set_visibility(not entry.get_visibility()))
        if kind is Kind.FOLDER:
            button = Gtk.Button(label="Choisir…")
            button.connect("clicked", lambda _button: self._choose_folder(entry))
            box = Gtk.Box(spacing=6)
            box.pack_start(entry, True, True, 0)
            box.pack_start(button, False, False, 0)
            return box, entry
        return entry, entry

    def get_text(self) -> str:
        kind, widget = self.field.kind, self._input
        if kind is Kind.NUMBER:
            return str(widget.get_value_as_int())
        if kind is Kind.SWITCH:
            return self.field.to_text(widget.get_active())
        if kind in (Kind.CHOICE, Kind.LANGUAGE):
            return widget.get_active_id() or ""
        return widget.get_text().strip()

    def set_text(self, text: str) -> None:
        kind, widget = self.field.kind, self._input
        if kind is Kind.NUMBER:
            widget.set_value(self.field.from_text(text) if text.strip() else self.field.minimum)
        elif kind is Kind.SWITCH:
            widget.set_active(self.field.from_text(text))
        elif kind in (Kind.CHOICE, Kind.LANGUAGE):
            value = str(self.field.from_text(text))
            if not widget.set_active_id(value):  # valeur hors liste (saisie à la main) : on l'ajoute
                widget.append(value, value)
                widget.set_active_id(value)
        else:
            widget.set_text(text.strip())

    def on_change(self, callback: Callable[[], None]) -> None:
        signal = {Kind.NUMBER: "value-changed", Kind.SWITCH: "notify::active"}.get(self.field.kind, "changed")
        self._input.connect(signal, lambda *_: callback())

    def _choose_folder(self, entry: Any) -> None:
        Gtk = self.Gtk
        dialog = Gtk.FileChooserDialog(title=self.field.label, transient_for=entry.get_toplevel(),
                                       action=Gtk.FileChooserAction.SELECT_FOLDER)
        dialog.add_buttons("Annuler", Gtk.ResponseType.CANCEL, "Choisir", Gtk.ResponseType.ACCEPT)
        current = os.path.expanduser(entry.get_text().strip())
        if os.path.isdir(current):
            dialog.set_current_folder(current)
        if dialog.run() == Gtk.ResponseType.ACCEPT:
            entry.set_text(home_relative(dialog.get_filename()))
        dialog.destroy()


def home_relative(path: str) -> str:
    """Écrit un dossier du dossier personnel sous la forme ~/… , comme dans le fichier par défaut."""
    home = os.path.expanduser("~")
    return "~" + path[len(home):] if path == home or path.startswith(home + os.sep) else path


class PlaceChooser:
    """Sélecteur des disques réseau connus de Thunar ; en choisir un appelle `on_choose`."""

    def __init__(self, Gtk: Any, places: list[NetworkPlace], on_choose: Callable[[NetworkPlace], None]) -> None:
        self.places = places
        self.widget = Gtk.ComboBoxText(sensitive=bool(places))
        self.widget.append("", "Choisir un disque pour préremplir…" if places else "Aucun disque réseau SFTP")
        for index, place in enumerate(places):
            self.widget.append(str(index), place.label)
        self.widget.set_active_id("")
        self.widget.connect("changed", lambda combo: combo.get_active_id() and on_choose(self.chosen()))
        text = ("Disques SFTP montés ou en favori dans Thunar : en choisir un remplit le serveur et le "
                "port et le dossier (à compléter si besoin), et passe la méthode à sftp.")
        self.help = Gtk.Label(xalign=0, wrap=True, max_width_chars=60, margin_bottom=8)
        self.help.set_markup(f"<small>{text}</small>")
        self.help.get_style_context().add_class("dim-label")

    def chosen(self) -> NetworkPlace:
        return self.places[int(self.widget.get_active_id())]
