"""Tests of the settings description for the editor (config/fields.py)."""

import configparser
import tempfile
import unittest
from pathlib import Path

from grinrip.config.fields import (
    FIELDS, SECTIONS, Field, Kind, changes_between, current_texts, fields_of, transfer_settings,
)
from grinrip.config.template import default_config_text
from tests.config.test_template import french_home
from grinrip.tracks.langcodes import known_languages


def template_settings() -> set[tuple[str, str]]:
    parser = configparser.ConfigParser(interpolation=None)
    parser.read_string(default_config_text())
    return {(section, key) for section in parser.sections() for key in parser[section]}


class FieldsTest(unittest.TestCase):
    def test_every_setting_of_the_template_has_a_field_and_back(self) -> None:
        self.assertEqual({(f.section, f.key) for f in FIELDS}, template_settings())
        self.assertEqual(len(FIELDS), len(template_settings()))  # no duplicate

    def test_every_section_has_a_tab_in_template_order(self) -> None:
        parser = configparser.ConfigParser(interpolation=None)
        parser.read_string(default_config_text())
        self.assertEqual(list(SECTIONS), parser.sections())
        self.assertTrue(all(fields_of(section) for section in SECTIONS))

    def test_every_field_has_a_label_and_help_from_the_template(self) -> None:
        for field in FIELDS:
            with self.subTest(field=field.key):
                self.assertTrue(field.label)
                self.assertTrue(field.help, "no comment in the template")
        destination = next(f for f in FIELDS if f.key == "destination")
        self.assertEqual(destination.help, "Folder where the ripped films are saved.")

    def test_choices_match_the_configuration_rules(self) -> None:
        method = next(f for f in FIELDS if f.key == "method")
        self.assertEqual(method.choices, ("rsync", "scp", "sftp"))
        self.assertIn("veryfast", next(f for f in FIELDS if f.key == "encoder_preset").choices)

    def test_round_trip_for_each_kind(self) -> None:
        examples = {
            Kind.FOLDER: ("~/Vidéos/grinrip", "~/Vidéos/grinrip"),
            Kind.NUMBER: ("30", 30),
            Kind.CHOICE: ("Veryfast", "veryfast"),
            Kind.SWITCH: ("yes", True),
            Kind.LANGUAGE: ("FR", "fr"),
            Kind.LANGUAGES: ("fr, EN,,es", ("fr", "en", "es")),
            Kind.TEXT: (" Fast 1080p30 ", "Fast 1080p30"),
            Kind.SECRET: ("abc123", "abc123"),
        }
        self.assertEqual(set(examples), set(Kind))
        for kind, (text, value) in examples.items():
            with self.subTest(kind=kind):
                field = Field("s", "k", "Libellé", kind)
                self.assertEqual(field.from_text(text), value)
                self.assertEqual(field.from_text(field.to_text(value)), value)
        self.assertEqual(Field("s", "k", "L", Kind.LANGUAGES).to_text(("fr", "en")), "fr, en")
        self.assertEqual(Field("s", "k", "L", Kind.SWITCH).to_text(False), "no")

    def test_bad_texts(self) -> None:
        with self.assertRaises(ValueError):
            Field("s", "k", "L", Kind.NUMBER).from_text("trente")
        with self.assertRaises(ValueError):
            Field("s", "k", "L", Kind.SWITCH).from_text("peut-être")
        self.assertIs(Field("s", "k", "L", Kind.SWITCH).from_text(""), False)

    def test_known_languages_sorted_by_name(self) -> None:
        languages = known_languages()
        self.assertEqual(languages[0], ("ar", "Arabic"))
        self.assertIn(("fr", "French"), languages)


class CurrentTextsTest(unittest.TestCase):
    def test_file_values_then_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config"
            path.write_text("[general]\ndialog_timeout = 45\n[transfer]\nhost = myserver\n", encoding="utf-8")
            texts = current_texts(path)
            self.assertEqual(texts[("general", "dialog_timeout")], "45")
            self.assertEqual(texts[("transfer", "host")], "myserver")
            self.assertEqual(texts[("encoding", "encoder_preset")], "fast")  # default value
            self.assertEqual(texts[("tmdb", "api_key")], "")
            self.assertEqual(len(texts), len(FIELDS))

    def test_missing_file_gives_defaults(self) -> None:
        with french_home():
            texts = current_texts(Path("/fichier/absent"))
        self.assertEqual(texts[("general", "destination")], "~/Vidéos/grinrip")

    def test_transfer_settings_from_typed_texts(self) -> None:
        texts = {("transfer", "method"): " SFTP ", ("transfer", "host"): "myserver ", ("transfer", "remote_path"): "/films",
                 ("transfer", "port"): " 2222 "}
        settings = transfer_settings(texts)
        self.assertEqual((settings.enabled, settings.method, settings.host, settings.remote_path, settings.port),
                         (True, "sftp", "myserver", "/films", 2222))
        texts[("transfer", "port")] = ""
        self.assertIsNone(transfer_settings(texts).port)

    def test_changes(self) -> None:
        original = {("general", "dialog_timeout"): "30", ("transfer", "host"): ""}
        edited = {("general", "dialog_timeout"): "30", ("transfer", "host"): "myserver"}
        self.assertEqual(changes_between(original, edited), {("transfer", "host"): "myserver"})


if __name__ == "__main__":
    unittest.main()
