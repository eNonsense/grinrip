"""Tests of grinrip's HandBrake preset (encoding/preset.py), without running HandBrakeCLI."""

import json
import tempfile
import unittest
from pathlib import Path

from grinrip.config.settings import ConfigError
from grinrip.encoding.preset import PRESET_NAME, SEARCH_KEY, prepare_preset, without_search

EXPORTED = {"PresetList": [{"PresetName": "grinrip", SEARCH_KEY: True, "VideoEncoder": "x264"}], "VersionMajor": 47}


class PresetTest(unittest.TestCase):
    def test_search_is_disabled(self) -> None:
        preset = json.loads(without_search(json.dumps(EXPORTED)))["PresetList"][0]
        self.assertEqual((preset[SEARCH_KEY], preset["VideoEncoder"]), (False, "x264"))

    def test_empty_export(self) -> None:
        with self.assertRaises(ValueError):
            without_search('{"PresetList": []}')

    def test_prepare(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "preset.json"
            commands: list[list[str]] = []

            def run(command: list[str]) -> tuple[int, str]:
                commands.append(command)
                Path(command[command.index("--preset-export-file") + 1]).write_text(json.dumps(EXPORTED))
                return 0, ""

            options = prepare_preset("Fast 1080p30", path, run)
            self.assertEqual(options, ["--preset-import-file", str(path), "--preset", PRESET_NAME])
            self.assertEqual(commands[0][commands[0].index("--preset") + 1], "Fast 1080p30")
            self.assertFalse(json.loads(path.read_text())["PresetList"][0][SEARCH_KEY])

    def test_unknown_preset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ConfigError, "« Rapide » est introuvable"):
                prepare_preset("Rapide", Path(tmp) / "preset.json", lambda command: (1, ""))


if __name__ == "__main__":
    unittest.main()
