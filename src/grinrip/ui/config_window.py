"""Fenêtre GTK de l'éditeur de configuration : un onglet par section de ~/.grinrip_config.

L'enregistrement passe par config/writer.py : seules les lignes des réglages
modifiés changent, et une valeur invalide n'est jamais écrite.
"""

import configparser
from html import escape
from pathlib import Path
from typing import Any

from grinrip.config.fields import SECTIONS, changes_between, current_texts, fields_of
from grinrip.config.settings import ConfigError
from grinrip.config.writer import save_config
from grinrip.delivery.network_places import NetworkPlace, known_places
from grinrip.ui.check_button import CheckButton, section_check
from grinrip.ui.config_widgets import FieldWidget, PlaceChooser
from grinrip.ui.dialogs import add_header, load_gtk, show_error_dialog

TITLE = "Grinrip – Configuration"
EXIT_OK = 0
EXIT_NO_DISPLAY = 2
EXIT_UNREADABLE = 3


class ConfigWindow:
    def __init__(self, Gtk: Any, GLib: Any, path: Path, texts: dict[tuple[str, str], str]) -> None:
        self.Gtk, self.GLib, self.path, self.original = Gtk, GLib, path, texts
        self.window = Gtk.Window(default_width=620, border_width=12)
        add_header(Gtk, GLib, self.window, TITLE)
        self.window.connect("delete-event", lambda *_: not self.close())
        self.widgets: dict[tuple[str, str], FieldWidget] = {}
        self.checks: dict[str, CheckButton] = {}
        notebook = Gtk.Notebook()
        for section, title in SECTIONS.items():
            notebook.append_page(self._page(section), Gtk.Label(label=title))
        self.save_button = Gtk.Button(label="Enregistrer")
        self.save_button.get_style_context().add_class("suggested-action")
        self.save_button.connect("clicked", lambda _button: self.save() and self.window.destroy())
        cancel = Gtk.Button(label="Fermer")
        cancel.connect("clicked", lambda _button: self.close() and self.window.destroy())
        buttons = Gtk.Box(spacing=6, halign=Gtk.Align.END)
        buttons.pack_start(cancel, False, False, 0)
        buttons.pack_start(self.save_button, False, False, 0)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.pack_start(notebook, True, True, 0)
        box.pack_start(buttons, False, False, 0)
        self.window.add(box)
        for key, widget in self.widgets.items():
            widget.set_text(texts[key])
            widget.on_change(self.refresh)
        self.refresh()

    def _page(self, section: str) -> Any:
        Gtk = self.Gtk
        grid = Gtk.Grid(column_spacing=12, row_spacing=4, border_width=12)
        first_row = 0
        if section == "transfer":
            self.place_chooser = PlaceChooser(Gtk, known_places(), self.fill_from_place)
            grid.attach(Gtk.Label(label="Disque réseau de Thunar", xalign=0), 0, 0, 1, 1)
            grid.attach(self.place_chooser.widget, 1, 0, 1, 1)
            grid.attach(self.place_chooser.help, 1, 1, 1, 1)
            first_row = 2
        for index, field in enumerate(fields_of(section)):
            row = first_row // 2 + index
            widget = FieldWidget(Gtk, field)
            self.widgets[(field.section, field.key)] = widget
            label = Gtk.Label(label=field.label, xalign=0, tooltip_text=field.help)
            help_text = Gtk.Label(xalign=0, wrap=True, max_width_chars=60, margin_bottom=8)
            help_text.set_markup(f"<small>{escape(field.help)}</small>")
            help_text.get_style_context().add_class("dim-label")
            widget.widget.set_tooltip_text(field.help)
            grid.attach(label, 0, 2 * row, 1, 1)
            grid.attach(widget.widget, 1, 2 * row, 1, 1)
            grid.attach(help_text, 1, 2 * row + 1, 1, 1)
        check = section_check(self.Gtk, self.GLib, section, self.edited_texts)
        if check:
            grid.attach(check.widget, 1, first_row + 2 * len(fields_of(section)), 1, 1)
            self.checks[section] = check
        return grid

    def fill_from_place(self, place: NetworkPlace) -> None:
        """Préremplit la copie réseau avec un disque connu de Thunar (accessible en SFTP)."""
        for key, text in (("enabled", "yes"), ("method", "sftp"), ("host", place.host),
                          ("port", str(place.port or "")), ("remote_path", place.remote_path)):
            self.widgets[("transfer", key)].set_text(text)

    def edited_texts(self) -> dict[tuple[str, str], str]:
        return {key: widget.get_text() for key, widget in self.widgets.items()}

    def has_changes(self) -> bool:
        return bool(changes_between(self.original, self.edited_texts()))

    def refresh(self) -> None:
        """Bouton Enregistrer actif s'il y a des modifications ; copie réseau grisée si désactivée."""
        self.save_button.set_sensitive(self.has_changes())
        copy_enabled = self.widgets[("transfer", "enabled")].get_text() == "yes"
        for (section, key), widget in self.widgets.items():
            if section == "transfer" and key != "enabled":
                widget.widget.set_sensitive(copy_enabled)
        self.checks["transfer"].widget.set_sensitive(copy_enabled)

    def save(self) -> bool:
        """Enregistre les modifications ; en cas de valeur invalide, l'explique et n'écrit rien."""
        edited = self.edited_texts()
        try:
            save_config(self.path, changes_between(self.original, edited))
        except ConfigError as error:
            self._message(self.Gtk.MessageType.ERROR, "Configuration non enregistrée", str(error))
            return False
        self.original = edited
        self.refresh()
        return True

    def close(self) -> bool:
        """Renvoie True si la fenêtre peut se fermer (après confirmation s'il reste des modifications)."""
        if not self.has_changes():
            return True
        Gtk = self.Gtk
        dialog = Gtk.MessageDialog(transient_for=self.window, message_type=Gtk.MessageType.QUESTION,
                                   text="Enregistrer les modifications ?")
        dialog.add_buttons("Ne pas enregistrer", Gtk.ResponseType.NO, "Annuler", Gtk.ResponseType.CANCEL,
                           "Enregistrer", Gtk.ResponseType.YES)
        response = dialog.run()
        dialog.destroy()
        if response == Gtk.ResponseType.YES:
            return self.save()
        return response == Gtk.ResponseType.NO

    def _message(self, kind: Any, text: str, detail: str) -> None:
        dialog = self.Gtk.MessageDialog(transient_for=self.window, message_type=kind, text=text,
                                        secondary_text=detail)
        dialog.add_button("Fermer", self.Gtk.ResponseType.CLOSE)
        dialog.run()
        dialog.destroy()


def run_config_editor(path: Path) -> int:
    """Ouvre l'éditeur et attend sa fermeture."""
    gtk = load_gtk()
    if gtk is None:
        print("Pas d'affichage graphique : modifier le fichier à la main :", path)
        return EXIT_NO_DISPLAY
    Gtk, GLib = gtk
    try:
        texts = current_texts(path)
    except configparser.Error as error:
        show_error_dialog(TITLE, f"Le fichier {path} est illisible : {error}\n\nCorrigez-le avec un éditeur de texte.")
        return EXIT_UNREADABLE
    editor = ConfigWindow(Gtk, GLib, path, texts)
    editor.window.connect("destroy", lambda _window: Gtk.main_quit())
    editor.window.show_all()
    Gtk.main()
    return EXIT_OK
