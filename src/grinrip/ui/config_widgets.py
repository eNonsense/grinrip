"""GTK fields of the configuration editor, one per setting type (see config/fields.py, Kind).

Each field reads and writes the setting text as it is written in the file:
value conversion is done by config/fields.py.
"""

import os
from collections.abc import Callable
from html import escape
from typing import Any

from grinrip.config.fields import Field, Kind
from grinrip.delivery.network_places import NetworkPlace
from grinrip.i18n import _
from grinrip.tracks.langcodes import known_languages


class FieldWidget:
    """Field of a setting: `widget` to place in the window, text read and written with get/set."""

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
            box.pack_start(Gtk.Label(label=_(self.field.unit) if self.field.unit else ""), False, False, 0)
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
        entry = Gtk.Entry(hexpand=True, placeholder_text=_(self.field.placeholder) if self.field.placeholder else "")
        if kind is Kind.SECRET:
            entry.set_visibility(False)
            entry.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY, "view-reveal-symbolic")
            entry.set_icon_tooltip_text(Gtk.EntryIconPosition.SECONDARY, _("Show or hide"))
            entry.connect("icon-press", lambda *_: entry.set_visibility(not entry.get_visibility()))
        if kind is Kind.FOLDER:
            button = Gtk.Button(label=_("Choose…"))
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
            if not widget.set_active_id(value):  # value not in the list (typed by hand): add it
                widget.append(value, value)
                widget.set_active_id(value)
        else:
            widget.set_text(text.strip())

    def on_change(self, callback: Callable[[], None]) -> None:
        signal = {Kind.NUMBER: "value-changed", Kind.SWITCH: "notify::active"}.get(self.field.kind, "changed")
        self._input.connect(signal, lambda *_: callback())

    def _choose_folder(self, entry: Any) -> None:
        Gtk = self.Gtk
        dialog = Gtk.FileChooserDialog(title=_(self.field.label), transient_for=entry.get_toplevel(),
                                       action=Gtk.FileChooserAction.SELECT_FOLDER)
        dialog.add_buttons(_("Cancel"), Gtk.ResponseType.CANCEL, _("Choose"), Gtk.ResponseType.ACCEPT)
        current = os.path.expanduser(entry.get_text().strip())
        if os.path.isdir(current):
            dialog.set_current_folder(current)
        if dialog.run() == Gtk.ResponseType.ACCEPT:
            entry.set_text(home_relative(dialog.get_filename()))
        dialog.destroy()


def home_relative(path: str) -> str:
    """Writes a folder inside the home folder as ~/…, as in the default file."""
    home = os.path.expanduser("~")
    return "~" + path[len(home):] if path == home or path.startswith(home + os.sep) else path


class PlaceChooser:
    """Chooser of the network disks known to the desktop; choosing one calls `on_choose`."""

    def __init__(self, Gtk: Any, places: list[NetworkPlace], on_choose: Callable[[NetworkPlace], None]) -> None:
        self.places = places
        self.widget = Gtk.ComboBoxText(sensitive=bool(places))
        self.widget.append("", _("Choose a disk to prefill…") if places else _("No SFTP network disk"))
        for index, place in enumerate(places):
            self.widget.append(str(index), place.label)
        self.widget.set_active_id("")
        self.widget.connect("changed", lambda combo: combo.get_active_id() and on_choose(self.chosen()))
        text = _("SFTP disks mounted or bookmarked in the file manager, and hosts of ~/.ssh/config: choosing "
                 "one fills in the server, the port and the folder (to complete if needed), and sets the "
                 "method to sftp.")
        self.help = Gtk.Label(xalign=0, wrap=True, max_width_chars=60, margin_bottom=8)
        self.help.set_markup(f"<small>{escape(text)}</small>")
        self.help.get_style_context().add_class("dim-label")

    def chosen(self) -> NetworkPlace:
        return self.places[int(self.widget.get_active_id())]
