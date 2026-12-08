"""Tests de l'éditeur de configuration (config_window.py, config_widgets.py).

Ces tests créent des fenêtres GTK sans les afficher ; ils sont ignorés sans
affichage graphique (lancer avec DISPLAY=:0 pour les exécuter).
"""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from grinrip.config.fields import FIELDS, Field, Kind, current_texts
from grinrip.config.settings import load_config
from grinrip.ui import check_button
from grinrip.ui.config_widgets import home_relative
from grinrip.ui.dialogs import load_gtk

GTK = load_gtk()
SAMPLES = {
    Kind.FOLDER: "~/Films", Kind.NUMBER: "45", Kind.CHOICE: None, Kind.SWITCH: "no",
    Kind.LANGUAGE: "es", Kind.LANGUAGES: "fr, en, es", Kind.TEXT: "Fast 720p30", Kind.SECRET: "clé-secrète",
}


class HomeRelativeTest(unittest.TestCase):
    def test_home_folder_is_written_with_a_tilde(self) -> None:
        with mock.patch("os.path.expanduser", return_value="/home/moi"):
            self.assertEqual(home_relative("/home/moi/Vidéos/grinrip"), "~/Vidéos/grinrip")
            self.assertEqual(home_relative("/home/moi"), "~")
            self.assertEqual(home_relative("/home/moitié/films"), "/home/moitié/films")
            self.assertEqual(home_relative("/media/disque"), "/media/disque")


@unittest.skipIf(GTK is None, "pas d'affichage graphique")
class WidgetTest(unittest.TestCase):
    def test_each_field_gives_back_the_text_it_shows(self) -> None:
        from grinrip.ui.config_widgets import FieldWidget

        Gtk, _ = GTK
        for field in FIELDS:
            with self.subTest(field=field.key):
                text = SAMPLES[field.kind] or field.choices[-1]
                widget = FieldWidget(Gtk, field)
                widget.set_text(text)
                self.assertEqual(widget.get_text(), text)

    def test_value_outside_the_list_is_kept(self) -> None:
        from grinrip.ui.config_widgets import FieldWidget

        widget = FieldWidget(GTK[0], Field("audio", "dub_language", "Langue", Kind.LANGUAGE))
        widget.set_text("eu")  # basque : absent de la liste des langues connues
        self.assertEqual(widget.get_text(), "eu")


@unittest.skipIf(GTK is None, "pas d'affichage graphique")
class WindowTest(unittest.TestCase):
    def setUp(self) -> None:
        from grinrip.ui import config_window
        from grinrip.delivery.network_places import NetworkPlace

        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / ".grinrip_config"
        self.path.write_text("# mes notes\n[general]\ndialog_timeout = 30\n", encoding="utf-8")
        places = [NetworkPlace("Monté : moi@nas:2222:/films", "moi@nas", "/films", 2222)]
        with mock.patch.object(config_window, "known_places", return_value=places):
            self.editor = config_window.ConfigWindow(*GTK, self.path, current_texts(self.path))

    def tearDown(self) -> None:
        self.editor.window.destroy()
        self._tmp.cleanup()

    def widget(self, section: str, key: str):
        return self.editor.widgets[(section, key)]

    def test_save_writes_only_the_changes(self) -> None:
        self.assertFalse(self.editor.save_button.get_sensitive())
        self.widget("general", "dialog_timeout").set_text("45")
        self.assertTrue(self.editor.save_button.get_sensitive())
        self.assertTrue(self.editor.save())
        self.assertEqual(self.path.read_text(encoding="utf-8"), "# mes notes\n[general]\ndialog_timeout = 45\n")
        self.assertFalse(self.editor.has_changes())
        self.assertEqual(load_config(self.path).dialog_timeout, 45)

    def test_invalid_value_is_refused(self) -> None:
        self.widget("transfer", "enabled").set_text("yes")  # sans serveur ni dossier : invalide
        with mock.patch.object(self.editor, "_message") as message:
            self.assertFalse(self.editor.save())
        self.assertIn("obligatoires", message.call_args[0][2])
        self.assertNotIn("transfer", self.path.read_text(encoding="utf-8"))

    def test_network_copy_fields_follow_the_switch(self) -> None:
        host = self.widget("transfer", "host").widget
        self.assertFalse(host.get_sensitive())
        self.widget("transfer", "enabled").set_text("yes")
        self.assertTrue(host.get_sensitive())

    def test_thunar_place_fills_the_network_copy(self) -> None:
        self.widget("transfer", "method").set_text("rsync")
        self.editor.place_chooser.widget.set_active_id("0")
        texts = self.editor.edited_texts()
        self.assertEqual([texts[("transfer", key)] for key in ("enabled", "method", "host", "port", "remote_path")],
                         ["yes", "sftp", "moi@nas", "2222", "/films"])
        self.assertTrue(self.widget("transfer", "host").widget.get_sensitive())

    def test_network_test_uses_the_values_typed_even_unsaved(self) -> None:
        from grinrip.ui import config_window
        from grinrip.config.checks import CheckResult

        for key, text in (("enabled", "yes"), ("method", "sftp"), ("host", "nas"), ("remote_path", "/films")):
            self.widget("transfer", key).set_text(text)
        seen = []

        def fake_check(settings):
            seen.append(settings)
            return CheckResult(False, "Échec : <injoignable> & co")

        check = self.editor.checks["transfer"]
        with mock.patch.object(check_button, "check_network_folder", fake_check):
            check.start()
            check.thread.join(timeout=5)
        Gtk = GTK[0]
        while Gtk.events_pending():
            Gtk.main_iteration()
        self.assertEqual((seen[0].method, seen[0].host, seen[0].remote_path), ("sftp", "nas", "/films"))
        self.assertIn("Échec : <injoignable> & co", check.result.get_text())
        self.assertTrue(check.button.get_sensitive())
        self.assertNotIn("nas", self.path.read_text(encoding="utf-8"))  # rien n'est enregistré

    def test_network_test_is_greyed_with_the_copy(self) -> None:
        self.assertFalse(self.editor.checks["transfer"].widget.get_sensitive())
        self.assertTrue(self.editor.checks["tmdb"].widget.get_sensitive())

    def test_close_without_changes_needs_no_question(self) -> None:
        self.assertTrue(self.editor.close())


if __name__ == "__main__":
    unittest.main()
