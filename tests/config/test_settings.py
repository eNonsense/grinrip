"""Tests of the configuration (config/settings.py)."""

import tempfile
import unittest
from pathlib import Path

from grinrip.config.settings import ConfigError, ensure_config_file, load_config
from grinrip.config.template import default_config_text
from tests.config.test_template import french_home


class ConfigTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / ".grinrip_config"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write(self, text: str) -> None:
        self.path.write_text(text, encoding="utf-8")

    def test_creates_file_with_defaults(self) -> None:
        self.assertTrue(ensure_config_file(self.path))
        self.assertEqual(self.path.read_text(encoding="utf-8"), default_config_text())

    def test_never_overwrites_existing_file(self) -> None:
        self.write("[general]\ndialog_timeout = 5\n")
        self.assertFalse(ensure_config_file(self.path))
        self.assertEqual(self.path.read_text(encoding="utf-8"), "[general]\ndialog_timeout = 5\n")

    def test_defaults_match_brief(self) -> None:
        with french_home() as home:
            config = load_config(self.path)  # missing file: default values
        self.assertEqual(config.destination, home / "Vidéos" / "grinrip")
        self.assertEqual(config.dialog_timeout, 30)
        self.assertEqual(config.episode_min_minutes, 20)
        self.assertEqual(config.preset, "Fast 1080p30")
        self.assertEqual(config.encoder_preset, "fast")
        self.assertEqual((config.dub_language, config.fallback_language), ("fr", "en"))
        self.assertEqual(config.subtitle_languages, ("fr", "en"))
        self.assertTrue(config.subtitle_hearing_impaired)
        self.assertTrue(config.subtitle_forced)
        self.assertEqual(config.tmdb_api_key, "")
        self.assertFalse(config.transfer.enabled)
        self.assertEqual(config.transfer.method, "rsync")

    def test_created_file_reads_as_defaults(self) -> None:
        ensure_config_file(self.path)
        self.assertEqual(load_config(self.path), load_config(Path(self._tmp.name) / "absent"))

    def test_user_value_overrides_default(self) -> None:
        self.write("[general]\ndestination = /srv/films\n[subtitles]\nlanguages = FR, es ,ko\n")
        config = load_config(self.path)
        self.assertEqual(config.destination, Path("/srv/films"))
        self.assertEqual(config.subtitle_languages, ("fr", "es", "ko"))
        self.assertEqual(config.dialog_timeout, 30)

    def test_transfer_enabled(self) -> None:
        self.write("[transfer]\nenabled = yes\nmethod = SCP\nhost = moi@nas\nremote_path = /films\n")
        transfer = load_config(self.path).transfer
        self.assertTrue(transfer.enabled)
        self.assertEqual((transfer.method, transfer.host, transfer.remote_path), ("scp", "moi@nas", "/films"))
        self.assertIsNone(transfer.port)  # empty by default: ssh chooses

    def test_transfer_port(self) -> None:
        self.write("[transfer]\nport = 2222\n")
        self.assertEqual(load_config(self.path).transfer.port, 2222)

    def assert_invalid(self, text: str, expected_message: str) -> None:
        self.write(text)
        with self.assertRaises(ConfigError) as caught:
            load_config(self.path)
        self.assertIn(expected_message, str(caught.exception))

    def test_invalid_values(self) -> None:
        self.assert_invalid("[general]\ndialog_timeout = vingt\n", "whole number")
        self.assert_invalid("[general]\ndialog_timeout = 0\n", "positive number")
        self.assert_invalid("[general]\nepisode_min_minutes = -5\n", "positive number")
        self.assert_invalid("[subtitles]\nforced = peut-être\n", "yes or no")
        self.assert_invalid("[audio]\ndub_language = fra\n", "two-letter")
        self.assert_invalid("[subtitles]\nlanguages = fr, english\n", "english")
        self.assert_invalid("[transfer]\nmethod = ftp\n", "rsync, scp or sftp")
        self.assert_invalid("[transfer]\nport = 70000\n", "port number")
        self.assert_invalid("[transfer]\nport = ssh\n", "port number")
        self.assert_invalid("[encoding]\nencoder_preset = turbo\n", "veryfast")
        self.assert_invalid("[transfer]\nenabled = yes\n", "required")

    def test_unknown_settings_are_reported(self) -> None:
        self.assert_invalid("[general]\ndestinaton = /srv\n", 'unknown setting "destinaton"')
        self.assert_invalid("[video]\ncodec = h265\n", "unknown section [video]")

    def test_unreadable_file(self) -> None:
        self.assert_invalid("pas de section\n", "unreadable file")


if __name__ == "__main__":
    unittest.main()
