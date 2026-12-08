"""Tests of the setup command (install.py), without touching the real system."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from grinrip.system import desktop
from grinrip.system import install
from grinrip.system.deps import Dependency
from grinrip.system.xfconf import Xfconf
from tests.system.fake_xfconf import FakeXfconfQuery

HANDBRAKE = Dependency("HandBrakeCLI", "encodage", "handbrake-cli", command="HandBrakeCLI")


class SetupTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.config = tmp / ".grinrip_config"
        self.destination = tmp / "Vidéos" / "grinrip"
        self.config.write_text(f"[general]\ndestination = {self.destination}\n", encoding="utf-8")
        self.backup = tmp / "backup.json"
        self.home = tmp / "home"
        self.query = FakeXfconfQuery()
        self.lines: list[str] = []
        self.commands: list[list[str]] = []

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def setup(self, missing: list[list[Dependency]], answer: bool = True, apt_code: int = 0) -> int:
        def run(command: list[str]) -> int:
            self.commands.append(command)
            return apt_code

        with mock.patch.object(install, "find_missing", side_effect=missing):
            return install.run_setup(
                self.config, out=self.lines.append, ask=lambda question: answer, run=run,
                xfconf=Xfconf(self.query), backup_path=self.backup, home=self.home,
            )

    def test_full_setup(self) -> None:
        self.assertEqual(self.setup([[]]), install.EXIT_OK)
        self.assertTrue(self.destination.is_dir())
        command = self.query.values[("thunar-volman", "/autoplay-video-cds/command")]
        self.assertIn("grinrip.py", command)
        self.assertTrue(self.backup.exists())
        self.assertEqual(self.commands, [])
        entry = desktop.applications_dir(self.home) / desktop.DESKTOP_FILE_NAME
        self.assertIn("Name=Grinrip – Configuration", entry.read_text(encoding="utf-8"))
        self.assertTrue(desktop.icon_file(self.home).exists())

    def test_second_setup_changes_nothing(self) -> None:
        self.setup([[]])
        writes = len(self.query.calls)
        self.lines.clear()
        self.assertEqual(self.setup([[]]), install.EXIT_OK)
        self.assertIn("Lancement automatique : déjà configuré.", self.lines)
        self.assertTrue(all("-s" not in call for call in self.query.calls[writes:]))

    def test_creates_missing_config(self) -> None:
        self.config.unlink()
        with mock.patch.object(install.Path, "mkdir"), mock.patch.object(install, "install_menu_entry"):
            self.setup([[]])  # do not create ~/Vidéos/grinrip
        self.assertTrue(self.config.exists())

    def test_refused_install_stops_before_xfconf(self) -> None:
        self.assertEqual(self.setup([[HANDBRAKE]], answer=False), install.EXIT_INCOMPLETE)
        self.assertEqual(self.commands, [])
        self.assertEqual(self.query.calls, [])

    def test_accepted_install_runs_apt_then_continues(self) -> None:
        self.assertEqual(self.setup([[HANDBRAKE], []]), install.EXIT_OK)
        self.assertEqual(self.commands, [["sudo", "apt", "install", "handbrake-cli"]])

    def test_failed_install_stops(self) -> None:
        self.assertEqual(self.setup([[HANDBRAKE]], apt_code=100), install.EXIT_INCOMPLETE)
        self.assertEqual(self.query.calls, [])

    def test_invalid_config_stops(self) -> None:
        self.config.write_text("[general]\ndialog_timeout = vingt\n", encoding="utf-8")
        self.assertEqual(self.setup([[]]), install.EXIT_BAD_CONFIG)

    def test_undo(self) -> None:
        self.setup([[]])
        self.assertEqual(install.run_undo(Xfconf(self.query), self.backup, self.lines.append, self.home), install.EXIT_OK)
        self.assertEqual(self.query.values, {})
        self.assertFalse((desktop.applications_dir(self.home) / desktop.DESKTOP_FILE_NAME).exists())
        self.assertFalse(desktop.icon_file(self.home).exists())
        self.assertIn("Entrée « Grinrip – Configuration » retirée du menu des applications.", self.lines)
        self.assertIn("Aucune sauvegarde", self._undo_again())

    def _undo_again(self) -> str:
        install.run_undo(Xfconf(self.query), self.backup, self.lines.append, self.home)
        return self.lines[-1]


if __name__ == "__main__":
    unittest.main()
