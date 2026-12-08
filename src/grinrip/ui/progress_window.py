"""GTK progress window, started as a separate process by ui.ProgressWindow.

Usage: python3 progress_window.py TITLE TEXT

Reads its standard input, one command per line:
  "42.5"         percentage of the bar (0 to 100);
  "# some text"  text shown under the bar;
  "~ some text"  suspends the remaining time estimate and shows this text in its place;
  "~"            resumes the estimate, computed from the next percentage.
End of input: the window closes (code 0). "Cancel" or closing the window,
after confirmation: code 3 (distinct from code 1 of a Python crash).
No graphical display: code 2.

Standalone script (no grinrip import) so that it can be started directly.
"""

import os
import sys
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, GLib, Gtk  # noqa: E402

EXIT_DONE = 0
EXIT_NO_DISPLAY = 2
EXIT_CANCELLED = 3
ICON_PATH = Path(__file__).with_name("grinrip.svg")
ICON_SIZES = (16, 24, 32, 48, 64, 128)  # a 512 px image would be ignored without an error


def remaining_text(started: float, now: float, first_percent: float, percent: float) -> str:
    """Remaining time estimate, from the speed observed since the first percentage received."""
    if percent - first_percent < 1 or now - started < 10:
        return "Temps restant : estimation en cours…"
    seconds = (now - started) * (100 - percent) / (percent - first_percent)
    hours, minutes = divmod(round(seconds / 60), 60)
    if hours:
        return f"Temps restant : {hours} h {minutes:02d} min"
    return f"Temps restant : {minutes} min" if minutes else "Temps restant : moins d'une minute"


def icon_pixbufs(sizes: tuple[int, ...]) -> list[GdkPixbuf.Pixbuf]:
    """The Grinrip icon in the requested sizes; empty list if it is unreadable."""
    try:
        return [GdkPixbuf.Pixbuf.new_from_file_at_size(str(ICON_PATH), size, size) for size in sizes]
    except GLib.Error:
        return []


def header_bar(title: str) -> Gtk.HeaderBar:
    """Title bar drawn by GTK, with the Grinrip icon left of the title."""
    header = Gtk.HeaderBar(title=title, show_close_button=True)
    for icon in icon_pixbufs((24,)):
        header.pack_start(Gtk.Image.new_from_pixbuf(icon))
    return header


class ProgressApp:
    def __init__(self, title: str, text: str) -> None:
        self.exit_code = EXIT_DONE
        self.started: float | None = None
        self.first_percent = 0.0
        self.estimating = True
        self.pending = b""
        self.window = Gtk.Window(title=title, border_width=12)
        self.window.set_titlebar(header_bar(title))
        self.window.set_default_size(460, -1)
        self.window.connect("delete-event", self.on_close)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.heading = Gtk.Label(label=text, xalign=0)
        self.bar = Gtk.ProgressBar(show_text=True)
        self.detail = Gtk.Label(label="", xalign=0)
        self.remaining = Gtk.Label(label="", xalign=0)
        cancel = Gtk.Button(label="Annuler")
        cancel.connect("clicked", lambda _button: self.confirm_cancel())
        buttons = Gtk.Box(halign=Gtk.Align.END)
        buttons.pack_start(cancel, False, False, 0)
        for widget in (self.heading, self.bar, self.detail, self.remaining, buttons):
            box.pack_start(widget, False, False, 0)
        self.window.add(box)
        GLib.io_add_watch(sys.stdin.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP, self.on_input)
        self.window.show_all()

    def on_input(self, fd: int, condition: int) -> bool:
        data = os.read(fd, 4096)
        if not data:  # end of input: the work is done
            Gtk.main_quit()
            return False
        *lines, self.pending = (self.pending + data).split(b"\n")
        for line in lines:
            self.handle(line.decode("utf-8", errors="replace").strip())
        return True

    def handle(self, line: str) -> None:
        if line.startswith("#"):
            self.detail.set_text(line[1:].strip())
            return
        if line.startswith("~"):
            self.set_estimating(line[1:].strip())
            return
        try:
            percent = min(100.0, max(0.0, float(line)))
        except ValueError:
            return
        self.bar.set_fraction(percent / 100)
        self.bar.set_text(f"{percent:.0f} %")
        if not self.estimating:
            return
        now = time.monotonic()
        if self.started is None:
            self.started, self.first_percent = now, percent
        self.remaining.set_text(remaining_text(self.started, now, self.first_percent, percent))

    def set_estimating(self, pause_text: str) -> None:
        """Non-empty text: estimate suspended. Empty: estimate restarted from scratch."""
        self.estimating = not pause_text
        self.started = None
        self.remaining.set_text(pause_text or "Temps restant : estimation en cours…")

    def on_close(self, _window: Gtk.Window, _event: object) -> bool:
        self.confirm_cancel()
        return True  # the window only closes if the cancellation is confirmed

    def confirm_cancel(self) -> None:
        dialog = Gtk.MessageDialog(
            transient_for=self.window, message_type=Gtk.MessageType.WARNING,
            text="Annuler l'encodage ?", secondary_text="Le fichier en cours sera supprimé.",
        )
        dialog.add_buttons("Continuer l'encodage", Gtk.ResponseType.NO, "Annuler l'encodage", Gtk.ResponseType.YES)
        confirmed = dialog.run() == Gtk.ResponseType.YES
        dialog.destroy()
        if confirmed:
            self.exit_code = EXIT_CANCELLED
            Gtk.main_quit()


def main() -> int:
    title, text = sys.argv[1], sys.argv[2]
    if not Gtk.init_check([])[0]:
        return EXIT_NO_DISPLAY
    icons = icon_pixbufs(ICON_SIZES)
    if icons:  # without a readable icon, the window keeps the theme's
        Gtk.Window.set_default_icon_list(icons)
    app = ProgressApp(title, text)
    Gtk.main()
    return app.exit_code


if __name__ == "__main__":
    sys.exit(main())
