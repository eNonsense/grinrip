"""Tests de l'entrée de menu et du lancement de l'éditeur (desktop.py), dans un dossier personnel temporaire."""

import sys
import tempfile
import unittest
from pathlib import Path

from grinrip.config.settings import default_config_path
from grinrip.system import desktop


class EntryTest(unittest.TestCase):
    def test_default_config_needs_no_option(self) -> None:
        self.assertEqual(desktop.editor_command(default_config_path()),
                         [sys.executable, str(desktop.ENTRY_POINT), "config"])

    def test_other_config_is_passed(self) -> None:
        self.assertEqual(desktop.editor_command(Path("/autre/config"))[2:], ["--config", "/autre/config", "config"])

    def test_desktop_file(self) -> None:
        lines = desktop.desktop_entry_text(Path("/mes réglages/100%.conf")).splitlines()
        self.assertEqual(lines[0], "[Desktop Entry]")
        self.assertIn("Name=Grinrip – Configuration", lines)
        self.assertIn("Icon=grinrip", lines)
        self.assertIn("Terminal=false", lines)
        exec_line = next(line for line in lines if line.startswith("Exec="))
        self.assertTrue(exec_line.endswith(' --config "/mes réglages/100%%.conf" config'))

    def test_install_then_remove(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            entry = desktop.install_menu_entry(default_config_path(), home)
            self.assertEqual(entry, home / ".local/share/applications/grinrip-config.desktop")
            self.assertEqual(desktop.icon_file(home).read_bytes(), desktop.ICON_PATH.read_bytes())
            desktop.install_menu_entry(default_config_path(), home)  # une seconde fois : sans erreur
            self.assertTrue(desktop.remove_menu_entry(home))
            self.assertFalse(entry.exists() or desktop.icon_file(home).exists())
            self.assertFalse(desktop.remove_menu_entry(home))

    def test_editor_is_started_apart(self) -> None:
        started: list[list[str]] = []
        desktop.open_config_editor(Path("/c"), started.append)
        self.assertEqual(started, [desktop.editor_command(Path("/c"))])


if __name__ == "__main__":
    unittest.main()
