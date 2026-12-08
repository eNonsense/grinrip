"""Tests of the in-place modification of the configuration (config/writer.py)."""

import tempfile
import unittest
from pathlib import Path

from grinrip.config.settings import ConfigError, load_config
from grinrip.config.template import default_config_text
from grinrip.config.writer import backup_path, save_config, template_comment, update_config_text

USER_TEXT = """\
# Ma configuration, avec mes notes.
[general]
# Mes films vont ici.
destination = ~/Films
dialog_timeout=20

[encoding]
encoder_preset : veryfast
# Note ajoutée à la main : essayer ultrafast un jour.

[transfer]
enabled = no
host =
"""


class UpdateTextTest(unittest.TestCase):
    def test_nothing_to_change(self) -> None:
        self.assertEqual(update_config_text(USER_TEXT, {}), USER_TEXT)

    def test_only_the_changed_lines_move(self) -> None:
        new = update_config_text(USER_TEXT, {("general", "dialog_timeout"): "45", ("transfer", "host"): "myserver"})
        self.assertEqual(new, USER_TEXT.replace("dialog_timeout=20", "dialog_timeout= 45")
                         .replace("host =\n", "host = myserver\n"))

    def test_separator_and_spacing_are_kept(self) -> None:
        new = update_config_text(USER_TEXT, {("encoding", "encoder_preset"): "fast"})
        self.assertIn("encoder_preset : fast\n", new)

    def test_empty_value(self) -> None:
        new = update_config_text(USER_TEXT, {("general", "destination"): ""})
        self.assertIn("\ndestination =\n", new)

    def test_section_and_key_ignore_case(self) -> None:
        new = update_config_text("[General]\nDestination = /a\n", {("general", "destination"): "/b"})
        self.assertEqual(new, "[General]\nDestination = /b\n")

    def test_missing_setting_goes_after_the_last_setting_of_its_section(self) -> None:
        new = update_config_text(USER_TEXT, {("encoding", "preset"): "Fast 720p30"})
        self.assertIn("encoder_preset : veryfast\n# HandBrake preset used for encoding.\n"
                      "preset = Fast 720p30\n# Note ajoutée", new)

    def test_missing_section_is_added_at_the_end(self) -> None:
        new = update_config_text(USER_TEXT, {("tmdb", "api_key"): "abc"})
        self.assertEqual(new, USER_TEXT + "\n[tmdb]\n" + "".join(template_comment("tmdb", "api_key")) + "api_key = abc\n")
        self.assertIn("TMDb", "".join(template_comment("tmdb", "api_key")))

    def test_file_without_final_newline(self) -> None:
        new = update_config_text("[general]\ndestination = /a", {("general", "dialog_timeout"): "9",
                                                                 ("audio", "dub_language"): "es"})
        self.assertTrue(new.startswith("[general]\ndestination = /a\n# Delay"))
        self.assertTrue(new.endswith("\ndialog_timeout = 9\n\n[audio]\n# The track in the original language is always "
                                     "kept, first.\n# Dubbing language added second (none if it is already the "
                                     "original language).\ndub_language = es\n"))

    def test_comment_that_looks_like_a_setting_is_untouched(self) -> None:
        text = "[general]\n# destination = /ancien\ndestination = /a\n"
        self.assertEqual(update_config_text(text, {("general", "destination"): "/b"}),
                         "[general]\n# destination = /ancien\ndestination = /b\n")

    def test_windows_line_endings_are_kept(self) -> None:
        new = update_config_text("[general]\r\ndestination = /a\r\n", {("general", "destination"): "/b"})
        self.assertEqual(new, "[general]\r\ndestination = /b\r\n")


class SaveTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / ".grinrip_config"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_save_keeps_comments_and_makes_a_backup(self) -> None:
        self.path.write_text(USER_TEXT, encoding="utf-8")
        self.path.chmod(0o600)
        config = save_config(self.path, {("general", "dialog_timeout"): "45"})
        self.assertEqual(config.dialog_timeout, 45)
        text = self.path.read_text(encoding="utf-8")
        self.assertIn("# Note ajoutée à la main : essayer ultrafast un jour.", text)
        self.assertEqual(load_config(self.path).dialog_timeout, 45)
        self.assertEqual(backup_path(self.path).read_text(encoding="utf-8"), USER_TEXT)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)  # permissions kept (API key)

    def test_invalid_value_writes_nothing(self) -> None:
        self.path.write_text(USER_TEXT, encoding="utf-8")
        with self.assertRaisesRegex(ConfigError, "dialog_timeout"):
            save_config(self.path, {("general", "dialog_timeout"): "trente"})
        self.assertEqual(self.path.read_text(encoding="utf-8"), USER_TEXT)
        self.assertFalse(backup_path(self.path).exists())

    def test_unknown_setting_writes_nothing(self) -> None:
        self.path.write_text(USER_TEXT, encoding="utf-8")
        with self.assertRaisesRegex(ConfigError, "unknown setting"):
            save_config(self.path, {("general", "couleur"): "bleu"})
        self.assertEqual(self.path.read_text(encoding="utf-8"), USER_TEXT)

    def test_unchanged_file_is_not_rewritten(self) -> None:
        self.path.write_text(USER_TEXT, encoding="utf-8")
        save_config(self.path, {("general", "dialog_timeout"): "20"})
        self.assertFalse(backup_path(self.path).exists())

    def test_missing_file_is_created_from_the_template(self) -> None:
        save_config(self.path, {("tmdb", "api_key"): "abc"})
        text = self.path.read_text(encoding="utf-8")
        self.assertEqual(text, default_config_text().replace("api_key =\n", "api_key = abc\n"))
        self.assertFalse(backup_path(self.path).exists())

    def test_no_temporary_file_is_left(self) -> None:
        self.path.write_text(USER_TEXT, encoding="utf-8")
        save_config(self.path, {("general", "dialog_timeout"): "45"})
        self.assertEqual(sorted(p.name for p in self.path.parent.iterdir()),
                         [".grinrip_config", ".grinrip_config.bak"])


if __name__ == "__main__":
    unittest.main()
