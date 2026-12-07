"""Tests des boîtes de dialogue (ui.py), avec un faux zenity."""

import io
import unittest

from grinrip import ui


def zenity_returning(code: int):
    calls: list[list[str]] = []

    def run(args: list[str]) -> int:
        calls.append(args)
        return code

    run.calls = calls  # type: ignore[attr-defined]
    return run


class FakeProgress:
    """Faux processus zenity --progress : mémorise ce qu'il reçoit."""

    def __init__(self) -> None:
        self.stdin = io.StringIO()
        self.exit_code: int | None = None
        self.terminated = False
        self.args: list[str] = []

    def __call__(self, args: list[str]) -> "FakeProgress":
        self.args = args
        return self

    def poll(self) -> int | None:
        return self.exit_code

    def terminate(self) -> None:
        self.terminated = True
        self.exit_code = -15

    def wait(self, timeout: float | None = None) -> int:
        return self.exit_code or 0

    def lines(self) -> list[str]:
        return self.stdin.getvalue().splitlines()


class AskRipTest(unittest.TestCase):
    def test_answers(self) -> None:
        self.assertTrue(ui.ask_rip("FILM", 20, run=zenity_returning(ui.ZENITY_OK)))
        self.assertFalse(ui.ask_rip("FILM", 20, run=zenity_returning(ui.ZENITY_CANCEL)))
        self.assertTrue(ui.ask_rip("FILM", 20, run=zenity_returning(ui.ZENITY_TIMEOUT)))

    def test_display_failure_starts_rip(self) -> None:
        self.assertTrue(ui.ask_rip("FILM", 20, run=zenity_returning(255)))

    def test_command(self) -> None:
        run = zenity_returning(0)
        ui.ask_rip("FILM <&>", 12, run=run)
        args = run.calls[0]
        self.assertEqual(args[:2], ["zenity", "--question"])
        self.assertEqual(args[args.index("--timeout") + 1], "12")
        self.assertIn("--no-markup", args)  # le nom du DVD est affiché tel quel
        self.assertIn("FILM <&>", args[args.index("--text") + 1])
        self.assertNotIn("épisodes", args[args.index("--text") + 1])

    def test_series_mentions_episodes(self) -> None:
        run = zenity_returning(0)
        ui.ask_rip("SERIE", 20, episodes=3, run=run)
        self.assertIn("DVD de série : 3 épisodes.", run.calls[0][run.calls[0].index("--text") + 1])


class ErrorTest(unittest.TestCase):
    def test_error(self) -> None:
        run = zenity_returning(0)
        ui.show_error("Échec du rip", run)
        self.assertEqual(run.calls[0][:2], ["zenity", "--error"])
        self.assertIn("Échec du rip", run.calls[0])


class ProgressTest(unittest.TestCase):
    def test_updates_are_sent(self) -> None:
        fake = FakeProgress()
        with ui.ProgressWindow("Encodage de A & B", start=fake) as window:
            window.update(12.7, "Titre <1> &\nsuite")
            window.update(150)
            window.update(-3)
        self.assertIn("Encodage de A &amp; B", fake.args)
        self.assertEqual(fake.lines(), ["# Titre <1> & suite", "12", "99", "0"])
        self.assertTrue(fake.terminated)

    def test_cancel(self) -> None:
        fake = FakeProgress()
        with ui.ProgressWindow("Encodage", start=fake) as window:
            self.assertFalse(window.cancelled)
            fake.exit_code = ui.ZENITY_CANCEL  # clic sur Annuler
            self.assertTrue(window.cancelled)
            window.update(50)
        self.assertEqual(fake.lines(), [])
        self.assertFalse(fake.terminated)

    def test_closed_pipe_is_ignored(self) -> None:
        fake = FakeProgress()
        fake.stdin.close()
        fake.stdin.write = lambda text: (_ for _ in ()).throw(BrokenPipeError())  # type: ignore[method-assign]
        with ui.ProgressWindow("Encodage", start=fake) as window:
            window.update(10)


if __name__ == "__main__":
    unittest.main()
