"""Title bar and icon of the grinrip windows, according to the desktop.

GNOME expects applications to draw their title bar themselves (GTK header
bar, here with the Grinrip icon left of the title). Elsewhere (Xfce, KDE,
Cinnamon, MATE…), a header bar looks foreign and loses the buttons of the
system title bar: the system draws it.

GTK is passed in rather than imported: the progress window (a separate
process) and the other windows load it their own way.
"""

import os
from pathlib import Path
from typing import Any

ICON_PATH = Path(__file__).with_name("grinrip.svg")
ICON_SIZES = (16, 24, 32, 48, 64, 128)  # a 512 px image would be ignored without an error


def gtk_draws_title_bar(desktops: str | None = None) -> bool:
    """True under GNOME (XDG_CURRENT_DESKTOP contains GNOME, as in "ubuntu:GNOME")."""
    desktops = os.environ.get("XDG_CURRENT_DESKTOP", "") if desktops is None else desktops
    return "gnome" in desktops.lower().split(":")


def icon_pixbuf(size: int) -> Any:
    """The Grinrip icon as an image of `size` pixels square; raises GLib.Error if it is unreadable."""
    from gi.repository import GdkPixbuf

    return GdkPixbuf.Pixbuf.new_from_file_at_size(str(ICON_PATH), size, size)


def set_default_icon(Gtk: Any, GLib: Any) -> None:
    """Gives the Grinrip icon to every window; without a readable icon, keeps the theme's."""
    try:
        Gtk.Window.set_default_icon_list([icon_pixbuf(size) for size in ICON_SIZES])
    except GLib.Error:
        pass


def add_header(Gtk: Any, GLib: Any, window: Any, title: str) -> None:
    """Title of the window; under GNOME, in a title bar drawn by GTK, with the Grinrip icon."""
    window.set_title(title)
    if not gtk_draws_title_bar():
        return
    header = Gtk.HeaderBar(title=title, show_close_button=True)
    try:
        header.pack_start(Gtk.Image.new_from_pixbuf(icon_pixbuf(24)))
    except GLib.Error:
        pass
    window.set_titlebar(header)
