#!/usr/bin/env python3
"""Window to choose the test VMs to stay connected to (vnc.sh select-sessions).

Usage: select.py "RUNNING VMS" "CONNECTED VMS"   (names separated by spaces)
One box per VM running, or connected: the connected ones are ticked. "Apply"
prints the VMs ticked, one per line (exit code 0); "Cancel" or closing the
window changes nothing (exit code 1).
"""
import sys

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402


def main() -> int:
    running, connected = sys.argv[1].split(), sys.argv[2].split()
    dialog = Gtk.Dialog(title="Test VMs — VNC connections")
    dialog.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Apply", Gtk.ResponseType.OK)
    dialog.set_default_response(Gtk.ResponseType.OK)
    box = dialog.get_content_area()
    box.set_border_width(12)
    box.set_spacing(6)
    box.add(Gtk.Label(label="Stay connected to:", xalign=0))
    boxes = {}
    for vm in sorted(set(running) | set(connected)):
        label = vm if vm in running else f"{vm} (switched off)"
        boxes[vm] = Gtk.CheckButton(label=label, active=vm in connected)
        box.add(boxes[vm])
    dialog.show_all()
    answer = dialog.run()
    chosen = [vm for vm, check in boxes.items() if check.get_active()]
    dialog.destroy()
    if answer != Gtk.ResponseType.OK:
        return 1
    print("\n".join(chosen))
    return 0


if __name__ == "__main__":
    sys.exit(main())
