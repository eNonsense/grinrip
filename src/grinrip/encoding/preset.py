"""Preset HandBrake utilisé par grinrip : celui de la configuration, sans sa recherche des sous-titres forcés.

Les presets officiels (« Fast 1080p30 »…) lancent d'eux-mêmes une recherche des
sous-titres de passages en langue étrangère, pour la seule langue de la première
piste audio, et ajoutent la piste trouvée, sans nom et activée par défaut, en plus
de celles demandées. grinrip fait cette recherche lui-même, langue par langue
(forced_search.py). Le preset est donc exporté, la recherche y est désactivée,
puis il est réimporté à chaque appel de HandBrakeCLI. Les presets enregistrés de
HandBrake ne sont pas modifiés.
"""

import json
from pathlib import Path

from grinrip.config.settings import ConfigError
from grinrip.disc.scan import Runner, run_command

PRESET_NAME = "grinrip"
SEARCH_KEY = "SubtitleAddForeignAudioSearch"


def export_command(preset: str, path: Path) -> list[str]:
    return ["HandBrakeCLI", "--preset", preset, "--preset-export", PRESET_NAME, "--preset-export-file", str(path)]


def without_search(text: str) -> str:
    """Preset exporté (JSON) dont la recherche automatique est désactivée ; lève ValueError s'il est vide."""
    data = json.loads(text)
    presets = data.get("PresetList") if isinstance(data, dict) else None
    if not presets:
        raise ValueError("aucun preset dans le fichier exporté")
    for preset in presets:
        preset[SEARCH_KEY] = False
    return json.dumps(data, indent=1, ensure_ascii=False)


def prepare_preset(preset: str, path: Path, run: Runner = run_command) -> list[str]:
    """Écrit le preset de grinrip dans `path` ; renvoie les options de HandBrakeCLI qui l'utilisent."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    run(export_command(preset, path))
    try:
        path.write_text(without_search(path.read_text(encoding="utf-8")), encoding="utf-8")
    except (OSError, ValueError):
        raise ConfigError(f"Le preset HandBrake « {preset} » est introuvable (réglage [encoding] preset).") from None
    return ["--preset-import-file", str(path), "--preset", PRESET_NAME]
