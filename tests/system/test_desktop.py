"""Tests of the menu entry of the package and of the editor launch (desktop.py)."""

import sys
import tempfile
import unittest
from pathlib import Path

from grinrip.config.settings import default_config_path
from grinrip.system import desktop

PO_DIR = Path(__file__).resolve().parents[2] / "po"


class EntryTest(unittest.TestCase):
    def test_default_config_needs_no_option(self) -> None:
        self.assertEqual(desktop.editor_command(default_config_path()),
                         [sys.executable, str(desktop.ENTRY_POINT), "config"])

    def test_other_config_is_passed(self) -> None:
        self.assertEqual(desktop.editor_command(Path("/autre/config"))[2:], ["--config", "/autre/config", "config"])

    def test_menu_entry_of_the_package(self) -> None:
        lines = desktop.menu_entry_text(PO_DIR).splitlines()
        self.assertEqual(lines[:2], ["[Desktop Entry]", "Type=Application"])
        self.assertIn("Name=Grinrip – Configuration", lines)
        self.assertIn("Name[fr]=Grinrip – Configuration", lines)
        self.assertIn("Comment=Set up the automatic ripping of DVDs", lines)
        self.assertIn("Comment[fr]=Régler le rip automatique des DVD", lines)
        self.assertIn("Exec=grinrip config", lines)
        self.assertIn("Icon=grinrip", lines)
        self.assertIn("Terminal=false", lines)
        self.assertIn("Categories=AudioVideo;Video;", lines)  # Multimedia, next to the video players

    def test_rip_entry_for_video_dvds(self) -> None:
        lines = desktop.rip_entry_text(PO_DIR).splitlines()
        self.assertIn("Name=Rip with grinrip", lines)
        self.assertIn("Name[fr]=Ripper avec grinrip", lines)
        self.assertIn("Exec=grinrip rip --from-desktop %f", lines)  # %f: the mount point (Nemo, Caja)
        self.assertIn("MimeType=x-content/video-dvd;", lines)
        self.assertIn("NoDisplay=true", lines)  # not in the applications menu
        self.assertFalse([line for line in lines if line.startswith("Categories=")])

    def test_menu_entry_without_translation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            text = desktop.menu_entry_text(Path(tmp))
        self.assertNotIn("[fr]", text)

    def test_editor_is_started_apart(self) -> None:
        started: list[list[str]] = []
        desktop.open_config_editor(Path("/c"), started.append)
        self.assertEqual(started, [desktop.editor_command(Path("/c"))])


if __name__ == "__main__":
    unittest.main()
