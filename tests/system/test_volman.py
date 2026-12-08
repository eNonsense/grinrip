"""Tests de l'accès à xfconf (xfconf.py) et du lancement automatique (volman.py)."""

import json
import shlex
import tempfile
import unittest
from pathlib import Path

from grinrip.system import volman
from grinrip.system.xfconf import Xfconf, XfconfError
from tests.system.fake_xfconf import FakeXfconfQuery

ENTRY = Path("/opt/mes scripts/src/grinrip.py")
COMMAND_KEY = ("thunar-volman", "/autoplay-video-cds/command")
ENABLED_KEY = ("thunar-volman", "/autoplay-video-cds/enabled")


class XfconfTest(unittest.TestCase):
    def test_get_set_reset(self) -> None:
        xfconf = Xfconf(FakeXfconfQuery())
        self.assertIsNone(xfconf.get("c", "/p"))
        xfconf.set("c", "/p", "string", "valeur avec espaces")
        self.assertEqual(xfconf.get("c", "/p"), "valeur avec espaces")
        xfconf.reset("c", "/p")
        self.assertIsNone(xfconf.get("c", "/p"))

    def test_write_failure_raises(self) -> None:
        with self.assertRaises(XfconfError):
            Xfconf(lambda args: (1, "")).set("c", "/p", "bool", "true")


class VolmanTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.backup = Path(self._tmp.name) / "state" / "backup.json"
        # État de départ observé sur le PC : VLC à l'insertion d'un DVD vidéo.
        self.query = FakeXfconfQuery({COMMAND_KEY: "vlc /dev/sr0", ENABLED_KEY: "false"})
        self.xfconf = Xfconf(self.query)
        self.settings = volman.wanted_settings(ENTRY)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_rip_command_quotes_paths_with_spaces(self) -> None:
        words = shlex.split(volman.rip_command(ENTRY))
        self.assertEqual(words[1:], [str(ENTRY), "rip", "%m"])

    def test_apply_sets_everything_and_saves_originals(self) -> None:
        self.assertFalse(volman.is_configured(self.xfconf, self.settings))
        volman.apply(self.xfconf, self.settings, self.backup)
        self.assertTrue(volman.is_configured(self.xfconf, self.settings))
        saved = {(s["channel"], s["prop"]): s["value"] for s in json.loads(self.backup.read_text())}
        self.assertEqual(saved[COMMAND_KEY], "vlc /dev/sr0")
        self.assertIsNone(saved[("thunar", "/misc-volume-management")])

    def test_second_apply_keeps_original_backup(self) -> None:
        volman.apply(self.xfconf, self.settings, self.backup)
        volman.apply(self.xfconf, self.settings, self.backup)
        self.assertIn("vlc /dev/sr0", self.backup.read_text())

    def test_restore_brings_back_original_state(self) -> None:
        original = dict(self.query.values)
        volman.apply(self.xfconf, self.settings, self.backup)
        self.assertTrue(volman.restore(self.xfconf, self.backup))
        self.assertEqual(self.query.values, original)  # propriétés absentes à l'origine supprimées
        self.assertFalse(self.backup.exists())

    def test_restore_without_backup(self) -> None:
        self.assertFalse(volman.restore(self.xfconf, self.backup))
        self.assertEqual(self.query.calls, [])


if __name__ == "__main__":
    unittest.main()
