"""Tests of the interface (interaction.py, dialogs.py, progress_window.py, preparation_window.py), without showing any window."""

import io
import unittest
from pathlib import Path
import xml.etree.ElementTree as ElementTree

from grinrip.ui import dialogs
from grinrip.ui import interaction
from grinrip.ui import preparation_window
from grinrip.ui import progress_window
from grinrip.ui import title_bar
from grinrip.ui.dialogs import ErrorChoice
from grinrip.ui.question import Answer, Reply, countdown_text
from grinrip.ui.remaining_time import remaining_text


def answering(answer: Answer, typed: str | None = None):
    """Fake rip question window: records what it shows and returns `answer`, with `typed` in the field."""
    calls: list[tuple[str, str, int, str, tuple[str, ...]]] = []

    def ask(title: str, text: str, timeout: int, field_label: str, choices: tuple[str, ...]) -> Reply:
        calls.append((title, text, timeout, field_label, choices))
        return Reply(answer, choices[0] if typed is None else typed)

    ask.calls = calls  # type: ignore[attr-defined]
    return ask


class FakeProgress:
    """Fake progress_window.py process: records what it receives."""

    def __init__(self) -> None:
        self.stdin = io.StringIO()
        self.received: str | None = None  # content received, once the input is closed
        self.exit_code: int | None = None
        self.terminated = False
        self.args: list[str] = []

    def __call__(self, args: list[str]) -> "FakeProgress":
        self.args = args
        real_close = self.stdin.close

        def close() -> None:  # closing the input ends the window
            self.received = self.stdin.getvalue()
            real_close()
            if self.exit_code is None:
                self.exit_code = 0

        self.stdin.close = close  # type: ignore[method-assign]
        return self

    def poll(self) -> int | None:
        return self.exit_code

    def terminate(self) -> None:
        self.terminated = True

    def wait(self, timeout: float | None = None) -> int:
        return self.exit_code or 0

    def lines(self) -> list[str]:
        return (self.received if self.received is not None else self.stdin.getvalue()).splitlines()


class AskRipTest(unittest.TestCase):
    def test_answers(self) -> None:
        self.assertEqual(interaction.ask_rip("FILM", "Film (2000)", 30, ask=answering(Answer.YES)), "Film (2000)")
        self.assertIsNone(interaction.ask_rip("FILM", "Film (2000)", 30, ask=answering(Answer.NO)))
        self.assertEqual(interaction.ask_rip("FILM", "Film (2000)", 30, ask=answering(Answer.TIMEOUT)), "Film (2000)")

    def test_name_changed_by_the_user(self) -> None:
        self.assertEqual(interaction.ask_rip("FILM", "Film (2000)", 30, ask=answering(Answer.YES, " Autre ")), "Autre")
        self.assertEqual(interaction.ask_rip("FILM", "Film (2000)", 30, ask=answering(Answer.YES, "  ")),
                         "Film (2000)")  # emptied field: the proposed name

    def test_display_failure_starts_rip(self) -> None:
        self.assertEqual(interaction.ask_rip("FILM", "Film", 30, ask=answering(Answer.UNAVAILABLE)), "Film")

    def test_text_and_timeout(self) -> None:
        ask = answering(Answer.YES)
        interaction.ask_rip("FILM <&>", "Film (2000)", 12, ask=ask)
        title, text, timeout, field_label, choices = ask.calls[0]
        self.assertEqual((title, timeout), ("Grinrip", 12))
        self.assertEqual(text, "A video DVD was inserted: FILM <&>\n\nDo you want to rip it?")
        # The name from TMDb first, then the volume name.
        self.assertEqual((field_label, choices), ("File name:", ("Film (2000)", "FILM <&>")))

    def test_volume_name_offered_once(self) -> None:
        ask = answering(Answer.YES)
        interaction.ask_rip("FILM", "FILM", 12, ask=ask)  # no TMDb match
        self.assertEqual(ask.calls[0][4], ("FILM",))
        self.assertEqual(interaction.ask_rip("FILM", "Film (2000)", 30, ask=answering(Answer.YES, "FILM")), "FILM")

    def test_series_mentions_episodes(self) -> None:
        ask = answering(Answer.YES)
        interaction.ask_rip("SERIE", "Série", 30, episodes=3, ask=ask)
        self.assertEqual(ask.calls[0][1],
                         "A video DVD was inserted: SERIE\nSeries DVD: 3 episodes.\n\nDo you want to rip it?")

    def test_countdown_text(self) -> None:
        self.assertEqual(countdown_text(30), "Without an answer, the rip starts in 30 seconds.")
        self.assertEqual(countdown_text(1), "Without an answer, the rip starts in 1 second.")


class TitleBarTest(unittest.TestCase):
    def test_gtk_draws_the_title_bar_under_gnome_only(self) -> None:
        for desktops, drawn in (("ubuntu:GNOME", True), ("GNOME", True), ("Budgie:GNOME", True), ("XFCE", False),
                                ("KDE", False), ("X-Cinnamon", False), ("MATE", False), ("", False)):
            with self.subTest(desktops):
                self.assertEqual(title_bar.gtk_draws_title_bar(desktops), drawn)


class IconTest(unittest.TestCase):
    def test_the_packaged_svg(self) -> None:
        root = ElementTree.parse(title_bar.ICON_PATH).getroot()
        self.assertEqual(root.tag, "{http://www.w3.org/2000/svg}svg")
        self.assertEqual(root.get("viewBox"), "0 0 512 512")

    def test_icon_is_loaded_in_small_sizes(self) -> None:
        """GTK ignores a too large icon without an error: the largest size must stay small."""
        self.assertLessEqual(max(title_bar.ICON_SIZES), 128)
        for size in title_bar.ICON_SIZES:
            icon = title_bar.icon_pixbuf(size)
            self.assertEqual((icon.get_width(), icon.get_height()), (size, size))


class ErrorTest(unittest.TestCase):
    def test_error(self) -> None:
        shown: list[tuple[str, str]] = []
        interaction.show_error("Rip failed", show=lambda title, message: shown.append((title, message)))
        self.assertEqual(shown, [("Grinrip", "Rip failed")])

    def test_config_error_button_opens_the_editor(self) -> None:
        opened: list[Path] = []
        for choice, expected in ((ErrorChoice.ACTION, [Path("/c")]), (ErrorChoice.CLOSE, [])):
            with self.subTest(choice):
                opened.clear()
                labels: list[str] = []
                interaction.show_error("Invalid configuration", Path("/c"),
                              show=lambda title, message, action: labels.append(action) or choice,
                              open_editor=opened.append)
                self.assertEqual((labels, opened), (["Edit configuration"], expected))


class ProgressTest(unittest.TestCase):
    def test_window_is_a_separate_python_process(self) -> None:
        fake = FakeProgress()
        with interaction.ProgressWindow("Encoding A & B", start=fake):
            pass
        self.assertTrue(fake.args[1].endswith("progress_window.py"))
        self.assertEqual(fake.args[2:], ["Grinrip", "Encoding A & B"])

    def test_updates_are_sent_then_input_closed(self) -> None:
        fake = FakeProgress()
        with interaction.ProgressWindow("Encoding", start=fake) as window:
            window.update(12.75, "Title <1> &\nnext")
            window.update(150)
            window.update(-3)
        self.assertEqual(fake.lines(), ["# Title <1> & next", "12.8", "100.0", "0.0"])
        self.assertFalse(fake.terminated)  # closed cleanly, by the end of its input

    def test_remaining_time_computed_by_grinrip(self) -> None:
        fake = FakeProgress()
        with interaction.ProgressWindow("Encoding", start=fake) as window:
            window.show_remaining("Time left:\n5 min")
        self.assertEqual(fake.lines(), ["~ Time left: 5 min"])

    def test_cancel(self) -> None:
        fake = FakeProgress()
        with interaction.ProgressWindow("Encoding", start=fake) as window:
            self.assertFalse(window.cancelled)
            fake.exit_code = interaction.PROGRESS_CANCELLED  # "Cancel" confirmed
            self.assertTrue(window.cancelled)
            window.update(50)
        self.assertEqual(fake.lines(), [])

    def test_window_failure_is_not_a_cancel(self) -> None:
        fake = FakeProgress()
        with interaction.ProgressWindow("Encoding", start=fake) as window:
            fake.exit_code = 2  # no graphical display
            self.assertFalse(window.cancelled)
            window.update(10)  # ignored without an error

    def test_remaining_time(self) -> None:
        self.assertEqual(remaining_text(0, 5, 0, 10), "Time left: estimating…")
        self.assertEqual(remaining_text(0, 600, 0, 10), "Time left: 1 h 30 min")
        self.assertEqual(remaining_text(0, 600, 0, 50), "Time left: 10 min")
        self.assertEqual(remaining_text(0, 20, 0, 98), "Time left: less than a minute")
        self.assertEqual(remaining_text(100, 700, 20, 30), "Time left: 1 h 10 min")



class PreparationTest(unittest.TestCase):
    def test_window_is_a_separate_python_process(self) -> None:
        fake = FakeProgress()
        with interaction.PreparationWindow("Preparing the DVD X", start=fake) as window:
            window.show_step("Reading\nthe DVD…")
        self.assertTrue(fake.args[1].endswith("preparation_window.py"))
        self.assertEqual(fake.args[2:], ["Grinrip", "Preparing the DVD X"])
        self.assertEqual(fake.lines(), ["# Reading the DVD…"])
        self.assertFalse(fake.terminated)

    def test_ignore(self) -> None:
        fake = FakeProgress()
        with interaction.PreparationWindow("Preparing", start=fake) as window:
            self.assertFalse(window.cancelled)
            fake.exit_code = preparation_window.EXIT_IGNORED
            self.assertTrue(window.cancelled)
            window.show_step("TMDb")  # window closed: ignored without an error
        self.assertEqual(fake.lines(), [])

    def test_window_failure_is_not_ignore(self) -> None:
        fake = FakeProgress()
        with interaction.PreparationWindow("Preparing", start=fake) as window:
            fake.exit_code = preparation_window.EXIT_NO_DISPLAY
            self.assertFalse(window.cancelled)

    def test_gtk_interface_gives_the_preparation_window(self) -> None:
        self.assertIsInstance(interaction.GtkInterface().preparing("x"), interaction.PreparationWindow)

if __name__ == "__main__":
    unittest.main()
