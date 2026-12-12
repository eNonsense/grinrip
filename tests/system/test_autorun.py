"""Tests of the rule: does the desktop start grinrip itself for a video DVD? (autorun.py)"""

import unittest

from grinrip.system.autorun import (RIP_ENTRY_ID, VIDEO_DVD, AutorunSettings, desktop_starts_grinrip,
                                    settings_schema)

# As found in the Mint 22.3 VMs: automatic start on, video DVDs in no list (the window).
MINT_DEFAULT = AutorunSettings(never=False, start_app=("x-content/unix-software",),
                               default_application="io.github.celluloid_player.Celluloid.desktop")


class SettingsSchemaTest(unittest.TestCase):
    def test_schema_of_each_desktop(self) -> None:
        self.assertEqual(settings_schema("X-Cinnamon"), "org.cinnamon.desktop.media-handling")
        self.assertEqual(settings_schema("MATE"), "org.mate.media-handling")
        self.assertEqual(settings_schema("ubuntu:GNOME"), "org.gnome.desktop.media-handling")

    def test_no_schema_for_kde_and_xfce(self) -> None:
        self.assertIsNone(settings_schema("KDE"))
        self.assertIsNone(settings_schema("XFCE"))
        self.assertIsNone(settings_schema(""))


class DesktopStartsGrinripTest(unittest.TestCase):
    def test_always_rip_with_grinrip(self) -> None:
        """"Always do this" with "Rip with grinrip": the desktop starts grinrip, the service holds back."""
        settings = AutorunSettings(never=False, start_app=("x-content/unix-software", VIDEO_DVD),
                                   default_application=RIP_ENTRY_ID)
        self.assertTrue(desktop_starts_grinrip(settings))

    def test_window_of_the_desktop_keeps_the_question(self) -> None:
        """Nemo or Caja show their window: the service still asks, with its countdown (nobody may be there)."""
        self.assertFalse(desktop_starts_grinrip(MINT_DEFAULT))

    def test_another_application_started_by_the_desktop(self) -> None:
        settings = AutorunSettings(never=False, start_app=(VIDEO_DVD,),
                                   default_application="io.github.celluloid_player.Celluloid.desktop")
        self.assertFalse(desktop_starts_grinrip(settings))

    def test_nothing_or_folder_for_video_dvds(self) -> None:
        self.assertFalse(desktop_starts_grinrip(AutorunSettings(never=False, ignore=(VIDEO_DVD,),
                                                                default_application=RIP_ENTRY_ID)))
        self.assertFalse(desktop_starts_grinrip(AutorunSettings(never=False, open_folder=(VIDEO_DVD,),
                                                                default_application=RIP_ENTRY_ID)))

    def test_automatic_start_off(self) -> None:
        """GNOME's default: autorun-never, even with grinrip as the default application."""
        settings = AutorunSettings(never=True, start_app=(VIDEO_DVD,), default_application=RIP_ENTRY_ID)
        self.assertFalse(desktop_starts_grinrip(settings))

    def test_desktop_without_these_settings(self) -> None:
        self.assertFalse(desktop_starts_grinrip(None))


if __name__ == "__main__":
    unittest.main()
