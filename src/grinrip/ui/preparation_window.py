"""GTK window shown while grinrip prepares the DVD (scan, TMDb…), before the rip question.

Started as a separate process by interaction.PreparationWindow, so that its
animation goes on while grinrip waits for HandBrakeCLI or TMDb.

Usage: python3 preparation_window.py TITLE TEXT

Reads its standard input, one command per line: "# some text" shows the step in
progress under the text. End of input: the window closes (code 0). "Ignore" or
closing the window: code 3. No graphical display: code 2.

The animation is the Grinrip disc, its reflection turning (disc_animation.py),
drawn by librsvg; without it, a GTK spinner. Started directly by its path, like
progress_window.py.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import gi  # noqa: E402

gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, GLib, Gtk  # noqa: E402

from grinrip.i18n import _  # noqa: E402
from grinrip.ui.disc_animation import frames  # noqa: E402
from grinrip.ui.title_bar import add_header, set_default_icon  # noqa: E402

EXIT_DONE = 0
EXIT_NO_DISPLAY = 2
EXIT_IGNORED = 3
DISC_SIZE = 96  # pixels
FRAME_MS = 60  # one turn in about 1.5 s


def disc_images() -> list[GdkPixbuf.Pixbuf]:
    """The frames of the animated disc; empty list if the SVG cannot be drawn."""
    images = []
    try:
        for svg in frames():
            loader = GdkPixbuf.PixbufLoader()
            loader.set_size(DISC_SIZE, DISC_SIZE)
            loader.write(svg.encode("utf-8"))
            loader.close()
            images.append(loader.get_pixbuf())
    except (GLib.Error, OSError, ValueError):
        return []
    return images


class PreparationApp:
    def __init__(self, title: str, text: str) -> None:
        self.exit_code = EXIT_DONE
        self.pending = b""
        self.images = disc_images()
        self.frame = 0
        self.window = Gtk.Window(title=title, border_width=12, resizable=False)
        add_header(Gtk, GLib, self.window, title)
        self.window.set_default_size(420, -1)
        self.window.connect("delete-event", self.on_close)
        self.disc = self.animation()
        heading = Gtk.Label(label=text, xalign=0, wrap=True, max_width_chars=40)
        self.step = Gtk.Label(label="", xalign=0)
        self.step.get_style_context().add_class("dim-label")
        ignore = Gtk.Button(label=_("Ignore"), tooltip_text=_("Do not rip this DVD"))
        ignore.connect("clicked", lambda _button: self.ignore())
        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, valign=Gtk.Align.CENTER)
        texts.pack_start(heading, False, False, 0)
        texts.pack_start(self.step, False, False, 0)
        row = Gtk.Box(spacing=16)
        row.pack_start(self.disc, False, False, 0)
        row.pack_start(texts, True, True, 0)
        buttons = Gtk.Box(halign=Gtk.Align.END)
        buttons.pack_start(ignore, False, False, 0)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.pack_start(row, False, False, 0)
        box.pack_start(buttons, False, False, 0)
        self.window.add(box)
        GLib.io_add_watch(sys.stdin.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP, self.on_input)
        self.window.show_all()

    def animation(self) -> Gtk.Widget:
        """The turning disc, or a spinner if the disc cannot be drawn."""
        if not self.images:
            spinner = Gtk.Spinner(width_request=48, height_request=48, active=True)
            return spinner
        GLib.timeout_add(FRAME_MS, self.next_frame)
        return Gtk.Image.new_from_pixbuf(self.images[0])

    def next_frame(self) -> bool:
        self.frame = (self.frame + 1) % len(self.images)
        self.disc.set_from_pixbuf(self.images[self.frame])
        return True

    def on_input(self, fd: int, condition: int) -> bool:
        data = os.read(fd, 4096)
        if not data:  # end of input: the preparation is over
            Gtk.main_quit()
            return False
        *lines, self.pending = (self.pending + data).split(b"\n")
        for line in lines:
            text = line.decode("utf-8", errors="replace").strip()
            if text.startswith("#"):
                self.step.set_text(text[1:].strip())
        return True

    def on_close(self, _window: Gtk.Window, _event: object) -> bool:
        self.ignore()
        return True

    def ignore(self) -> None:
        self.exit_code = EXIT_IGNORED
        Gtk.main_quit()


def main() -> int:
    title, text = sys.argv[1], sys.argv[2]
    if not Gtk.init_check([])[0]:
        return EXIT_NO_DISPLAY
    set_default_icon(Gtk, GLib)
    app = PreparationApp(title, text)
    Gtk.main()
    return app.exit_code


if __name__ == "__main__":
    sys.exit(main())
