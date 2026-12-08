"""Check button ("Test…") of the configuration editor, with its result shown next to it.

The check runs in a separate thread so that the window stays responsive; its
result comes back to the interface thread through GLib.idle_add.
"""

import threading
from collections.abc import Callable
from functools import partial
from html import escape
from typing import Any

from grinrip.config.checks import CheckResult, check_network_folder, check_tmdb_key
from grinrip.config.fields import transfer_settings
from grinrip.i18n import _

# Called in the interface thread (reading the fields), it returns the check to run outside that thread.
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
        self.result.set_text(_("Testing…"))
        self.thread = threading.Thread(target=lambda: self.GLib.idle_add(self.show, check()), daemon=True)
        self.thread.start()

    def show(self, result: CheckResult) -> bool:
        sign, color = ("✔", "#5fb85f") if result.ok else ("✖", "#e05d5d")
        self.result.set_markup(f'<span foreground="{color}">{sign}</span> {escape(result.message)}')
        self.button.set_sensitive(True)
        return False  # single call


def section_check(Gtk: Any, GLib: Any, section: str,
                  edited_texts: Callable[[], dict[tuple[str, str], str]]) -> CheckButton | None:
    """Check button of the TMDb and network copy tabs, with the typed values (even unsaved)."""
    checks = {
        "tmdb": (_("Test the TMDb key"), lambda texts: partial(check_tmdb_key, texts[("tmdb", "api_key")])),
        "transfer": (_("Test the network disk"), lambda texts: partial(check_network_folder, transfer_settings(texts))),
    }
    if section not in checks:
        return None
    label, prepare = checks[section]
    return CheckButton(Gtk, GLib, label, lambda: prepare(edited_texts()))
