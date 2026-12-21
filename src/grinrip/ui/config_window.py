"""GTK window of the configuration editor: one tab per section of ~/.grinrip_config.

Saving goes through config/writer.py: only the lines of the changed settings
change, and an invalid value is never written.
"""

import configparser
from html import escape
from pathlib import Path
from typing import Any

from grinrip.config.fields import SECTIONS, changes_between, current_texts, fields_of
from grinrip.config.settings import ConfigError
from grinrip.config.writer import save_config
from grinrip.delivery.network_places import NetworkPlace, known_places
from grinrip.i18n import N_, _
from grinrip.ui.about_page import about_page
from grinrip.ui.check_button import CheckButton, section_check
from grinrip.ui.config_widgets import FieldWidget, PlaceChooser
from grinrip.ui.dialogs import load_gtk, show_error_dialog
from grinrip.ui.title_bar import add_header

TITLE = N_("Grinrip – Configuration")  # translated when shown
EXIT_OK = 0
EXIT_NO_DISPLAY = 2
EXIT_UNREADABLE = 3


class ConfigWindow:
    def __init__(self, Gtk: Any, GLib: Any, path: Path, texts: dict[tuple[str, str], str]) -> None:
        self.Gtk, self.GLib, self.path, self.original = Gtk, GLib, path, texts
        self.window = Gtk.Window(default_width=620, border_width=12)
        add_header(Gtk, GLib, self.window, _(TITLE))
        self.window.connect("delete-event", lambda *_: not self.close())
        self.widgets: dict[tuple[str, str], FieldWidget] = {}
        self.checks: dict[str, CheckButton] = {}
        notebook = Gtk.Notebook()
        for section, title in SECTIONS.items():
            notebook.append_page(self._page(section), Gtk.Label(label=_(title)))
        notebook.append_page(about_page(Gtk), Gtk.Label(label=_("About")))
        self.save_button = Gtk.Button(label=_("Save"))
        self.save_button.get_style_context().add_class("suggested-action")
        self.save_button.connect("clicked", lambda _button: self.save() and self.window.destroy())
        cancel = Gtk.Button(label=_("Close"))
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
            grid.attach(Gtk.Label(label=_("Known network disk"), xalign=0), 0, 0, 1, 1)
            grid.attach(self.place_chooser.widget, 1, 0, 1, 1)
            grid.attach(self.place_chooser.help, 1, 1, 1, 1)
            first_row = 2
        for index, field in enumerate(fields_of(section)):
            row = first_row // 2 + index
            widget = FieldWidget(Gtk, field)
            self.widgets[(field.section, field.key)] = widget
            label = Gtk.Label(label=_(field.label), xalign=0, tooltip_text=field.help)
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
        """Prefills the network copy with a disk known to the desktop (reachable over SFTP).

        An SSH host has no folder: the one already entered is kept.
        """
        for key, text in (("enabled", "yes"), ("method", "sftp"), ("host", place.host),
                          ("port", str(place.port or "")), ("remote_path", place.remote_path)):
            if text or key != "remote_path":
                self.widgets[("transfer", key)].set_text(text)

    def edited_texts(self) -> dict[tuple[str, str], str]:
        return {key: widget.get_text() for key, widget in self.widgets.items()}

    def has_changes(self) -> bool:
        return bool(changes_between(self.original, self.edited_texts()))

    def refresh(self) -> None:
        """Save button enabled if there are changes; network copy greyed out if disabled."""
        self.save_button.set_sensitive(self.has_changes())
        copy_enabled = self.widgets[("transfer", "enabled")].get_text() == "yes"
        for (section, key), widget in self.widgets.items():
            if section == "transfer" and key != "enabled":
                widget.widget.set_sensitive(copy_enabled)
        self.checks["transfer"].widget.set_sensitive(copy_enabled)

    def save(self) -> bool:
        """Saves the changes; on an invalid value, explains it and writes nothing."""
        edited = self.edited_texts()
        try:
            save_config(self.path, changes_between(self.original, edited))
        except ConfigError as error:
            self._message(self.Gtk.MessageType.ERROR, _("Configuration not saved"), str(error))
            return False
        self.original = edited
        self.refresh()
        return True

    def close(self) -> bool:
        """Returns True if the window may close (after confirmation if there are unsaved changes)."""
        if not self.has_changes():
            return True
        Gtk = self.Gtk
        dialog = Gtk.MessageDialog(transient_for=self.window, message_type=Gtk.MessageType.QUESTION,
                                   text=_("Save the changes?"))
        dialog.add_buttons(_("Don't save"), Gtk.ResponseType.NO, _("Cancel"), Gtk.ResponseType.CANCEL,
                           _("Save"), Gtk.ResponseType.YES)
        response = dialog.run()
        dialog.destroy()
        if response == Gtk.ResponseType.YES:
            return self.save()
        return response == Gtk.ResponseType.NO

    def _message(self, kind: Any, text: str, detail: str) -> None:
        dialog = self.Gtk.MessageDialog(transient_for=self.window, message_type=kind, text=text,
                                        secondary_text=detail)
        dialog.add_button(_("Close"), self.Gtk.ResponseType.CLOSE)
        dialog.run()
        dialog.destroy()


def run_config_editor(path: Path) -> int:
    """Opens the editor and waits until it is closed."""
    gtk = load_gtk()
    if gtk is None:
        print(_("No graphical display: edit the file by hand: {path}").format(path=path))
        return EXIT_NO_DISPLAY
    Gtk, GLib = gtk
    try:
        texts = current_texts(path)
    except configparser.Error as error:
        show_error_dialog(_(TITLE), _("The file {path} is unreadable: {error}\n\nFix it with a text editor.").format(
            path=path, error=error))
        return EXIT_UNREADABLE
    editor = ConfigWindow(Gtk, GLib, path, texts)
    editor.window.connect("destroy", lambda _window: Gtk.main_quit())
    editor.window.show_all()
    Gtk.main()
    return EXIT_OK
