"""HandBrake preset used by grinrip: the one of the configuration, without its search for forced subtitles.

The official presets ("Fast 1080p30"…) run by themselves a search for the
subtitles of foreign-language passages, for the language of the first audio
track only, and add the track found, unnamed and enabled by default, on top of
the ones requested. grinrip does this search itself, language by language
(forced_search.py). The preset is therefore exported, the search is turned off
in it, then it is imported again at each call to HandBrakeCLI. HandBrake's
saved presets are not modified.
"""

import json
from pathlib import Path

from grinrip.config.settings import ConfigError
from grinrip.disc.scan import Runner, run_command
from grinrip.i18n import _

PRESET_NAME = "grinrip"
SEARCH_KEY = "SubtitleAddForeignAudioSearch"


def export_command(preset: str, path: Path) -> list[str]:
    return ["HandBrakeCLI", "--preset", preset, "--preset-export", PRESET_NAME, "--preset-export-file", str(path)]


def without_search(text: str) -> str:
    """Exported preset (JSON) with its automatic search turned off; raise ValueError if it is empty."""
    data = json.loads(text)
    presets = data.get("PresetList") if isinstance(data, dict) else None
    if not presets:
        raise ValueError("no preset in the exported file")
    for preset in presets:
        preset[SEARCH_KEY] = False
    return json.dumps(data, indent=1, ensure_ascii=False)


def prepare_preset(preset: str, path: Path, run: Runner = run_command) -> list[str]:
    """Write grinrip's preset to `path`; return the HandBrakeCLI options that use it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    run(export_command(preset, path))
    try:
        path.write_text(without_search(path.read_text(encoding="utf-8")), encoding="utf-8")
    except (OSError, ValueError):
        message = _("HandBrake preset \"{preset}\" not found ([encoding] preset setting).")
        raise ConfigError(message.format(preset=preset)) from None
    return ["--preset-import-file", str(path), "--preset", PRESET_NAME]
