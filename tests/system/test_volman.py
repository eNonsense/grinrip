"""Tests of the xfconf access (xfconf.py) and of the restore of thunar-volman (volman.py)."""

import json
import tempfile
import unittest
from pathlib import Path

from grinrip.system import volman
from grinrip.system.xfconf import Xfconf, XfconfError
from tests.system.fake_xfconf import FakeXfconfQuery

COMMAND_KEY = ("thunar-volman", "/autoplay-video-cds/command")
ENABLED_KEY = ("thunar-volman", "/autoplay-video-cds/enabled")
MANAGEMENT_KEY = ("thunar", "/misc-volume-management")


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
        # State left by a former setup; before it, VLC played the video DVDs.
        self.query = FakeXfconfQuery({COMMAND_KEY: "python3 grinrip.py rip %m", ENABLED_KEY: "true",
                                      MANAGEMENT_KEY: "true"})
        self.xfconf = Xfconf(self.query)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def save_backup(self) -> None:
        saved = [{"channel": COMMAND_KEY[0], "prop": COMMAND_KEY[1], "value_type": "string", "value": "vlc /dev/sr0"},
                 {"channel": ENABLED_KEY[0], "prop": ENABLED_KEY[1], "value_type": "bool", "value": "false"},
                 {"channel": MANAGEMENT_KEY[0], "prop": MANAGEMENT_KEY[1], "value_type": "bool", "value": None}]
        self.backup.parent.mkdir(parents=True)
        self.backup.write_text(json.dumps(saved), encoding="utf-8")

    def test_restore_brings_back_original_state(self) -> None:
        self.save_backup()
        self.assertTrue(volman.restore(self.xfconf, self.backup))
        # properties absent at first are deleted
        self.assertEqual(self.query.values, {COMMAND_KEY: "vlc /dev/sr0", ENABLED_KEY: "false"})
        self.assertFalse(self.backup.exists())

    def test_restore_without_backup(self) -> None:
        self.assertFalse(volman.restore(self.xfconf, self.backup))
        self.assertEqual(self.query.calls, [])


if __name__ == "__main__":
    unittest.main()
