""""About" tab of the configuration editor: grinrip's version and the TMDb attribution.

The TMDb terms of use require the TMDb logo (an approved one: ui/tmdb.svg,
"Primary short (blue)" from https://www.themoviedb.org/about/logos-attribution)
and the notice below, in an "About" or "Credits" section of the application.
The notice is shown in English, word for word, under its translation.
"""

from pathlib import Path
from typing import Any

from grinrip import __version__
from grinrip.i18n import _

GRINRIP_ICON = Path(__file__).with_name("grinrip.svg")
TMDB_LOGO = Path(__file__).with_name("tmdb.svg")
TMDB_NOTICE = ("This program uses TMDB and the TMDB APIs but is not endorsed, certified, "
               "or otherwise approved by TMDB.")  # wording required by the TMDb terms of use


def about_page(Gtk: Any) -> Any:
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, border_width=24, valign=Gtk.Align.CENTER)
    box.pack_start(_image(Gtk, GRINRIP_ICON, 64), False, False, 0)
    box.pack_start(_label(Gtk, f"<big><b>grinrip {__version__}</b></big>"), False, False, 0)
    box.pack_start(_label(Gtk, _("Automatic DVD ripping on Linux.")), False, False, 0)
    box.pack_start(Gtk.Separator(), False, False, 6)
    box.pack_start(_image(Gtk, TMDB_LOGO, 160), False, False, 0)
    box.pack_start(_label(Gtk, _("The name, year and original language of the films come from TMDb.\n"
                                 "grinrip uses TMDb and its API, but is neither endorsed, certified\n"
                                 "nor otherwise approved by TMDb.")), False, False, 0)
    box.pack_start(_label(Gtk, f"<small>{TMDB_NOTICE}</small>"), False, False, 0)
    return box


def _image(Gtk: Any, path: Path, width: int) -> Any:
    from gi.repository import GdkPixbuf

    pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), width, -1, True)
    return Gtk.Image.new_from_pixbuf(pixbuf)


def _label(Gtk: Any, markup: str) -> Any:
    label = Gtk.Label(justify=Gtk.Justification.CENTER, wrap=True, selectable=True)
    label.set_markup(markup)
    return label
