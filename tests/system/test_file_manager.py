"""Tests of the choice of the file manager according to the desktop (file_manager.py)."""

import unittest

from grinrip.system.file_manager import DesktopFileManager, FolderApp, desktop_file_manager

NAUTILUS = FolderApp("org.gnome.Nautilus.desktop", "nautilus", "GNOME;GTK;Utility;Core;FileManager;")
BAOBAB = FolderApp("org.gnome.baobab.desktop", "baobab", "GTK;GNOME;System;Filesystem;Utility;")


def installed(*commands: str):
    return lambda command: f"/usr/bin/{command}" if command in commands else None


class DesktopFileManagerTest(unittest.TestCase):
    def test_file_manager_of_each_desktop(self) -> None:
        everything = installed("nautilus", "nemo", "caja", "thunar", "dolphin")
        for desktops, command in (("ubuntu:GNOME", "nautilus"), ("X-Cinnamon", "nemo"), ("MATE", "caja"),
                                  ("XFCE", "thunar"), ("KDE", "dolphin"), ("Unity", "nautilus")):
            with self.subTest(desktops):
                self.assertEqual(desktop_file_manager(desktops, everything), command)

    def test_first_installed_candidate(self) -> None:
        self.assertEqual(desktop_file_manager("Budgie:GNOME", installed("nautilus")), "nautilus")

    def test_unknown_desktop_or_missing_file_manager(self) -> None:
        self.assertIsNone(desktop_file_manager("Hyprland", installed("thunar")))
        self.assertIsNone(desktop_file_manager("XFCE", installed("nautilus")))
        self.assertIsNone(desktop_file_manager("", installed("thunar")))

    def started(self, desktops: str, which, default_app: FolderApp | None) -> list[list[str]]:
        commands: list[list[str]] = []
        manager = DesktopFileManager(desktops, which, lambda: default_app, commands.append)
        manager.open_folder("sftp://moi@nas:2222/films")
        return commands

    def test_opens_the_folder_with_the_desktop_file_manager(self) -> None:
        self.assertEqual(self.started("XFCE", installed("thunar"), BAOBAB), [["thunar", "sftp://moi@nas:2222/films"]])

    def test_falls_back_on_the_default_folder_application(self) -> None:
        self.assertEqual(self.started("Hyprland", installed(), NAUTILUS), [["nautilus", "sftp://moi@nas:2222/films"]])

    def test_default_application_that_is_not_a_file_manager_is_refused(self) -> None:
        with self.assertRaisesRegex(OSError, "baobab"):
            self.started("Hyprland", installed(), BAOBAB)
        with self.assertRaises(OSError):
            self.started("Hyprland", installed(), None)


if __name__ == "__main__":
    unittest.main()
