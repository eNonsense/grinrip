#!/usr/bin/env python3
"""Window shown in place of a lost VNC connection, until vnc.sh reopens the viewer.

Usage: waiting.py VM SECONDS STATUS_FILE
STATUS_FILE holds the result of the last attempt, written by vnc.sh.
"""
import os
import sys
import time

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402


def main() -> None:
    vm, period, status_file = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    window = Gtk.Window(title=f"{vm} — VNC déconnecté")
    window.set_default_size(460, 140)
    window.connect("destroy", Gtk.main_quit)
    label = Gtk.Label()
    label.set_justify(Gtk.Justification.CENTER)
    label.set_line_wrap(True)
    window.add(label)

    def tick() -> bool:
        try:
            with open(status_file, encoding="utf-8") as status:
                last = status.read().strip()
            elapsed = int(time.time() - os.path.getmtime(status_file))
        except OSError:
            last, elapsed = "", 0
        remaining = max(0, period - elapsed)
        label.set_markup(
            f"<b>{GLib.markup_escape_text(vm)}</b> : connexion perdue\n\n"
            f"{GLib.markup_escape_text(last)}\n"
            f"Nouvel essai toutes les {period} s (dans {remaining} s)"
        )
        return True

    tick()
    GLib.timeout_add_seconds(1, tick)
    window.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
