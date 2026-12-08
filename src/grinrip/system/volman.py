"""Lancement automatique à l'insertion d'un DVD vidéo, via thunar-volman.

Les valeurs d'origine sont sauvegardées avant toute modification, pour pouvoir
les restaurer (setup --undo).
"""

import json
import shlex
import sys
from dataclasses import dataclass
from pathlib import Path

from grinrip.system.xfconf import Xfconf


@dataclass(frozen=True)
class Setting:
    channel: str
    prop: str
    value_type: str
    value: str


def rip_command(entry_point: Path) -> str:
    """Commande lancée par thunar-volman ; %m est remplacé par le point de montage."""
    return f"{shlex.quote(sys.executable)} {shlex.quote(str(entry_point))} rip %m"


def wanted_settings(entry_point: Path) -> list[Setting]:
    return [
        Setting("thunar", "/misc-volume-management", "bool", "true"),
        Setting("thunar-volman", "/automount-media/enabled", "bool", "true"),
        Setting("thunar-volman", "/autoplay-video-cds/enabled", "bool", "true"),
        Setting("thunar-volman", "/autoplay-video-cds/command", "string", rip_command(entry_point)),
    ]


def default_backup_path() -> Path:
    return Path.home() / ".local" / "state" / "grinrip" / "xfconf-backup.json"


def is_configured(xfconf: Xfconf, settings: list[Setting]) -> bool:
    return all(xfconf.get(s.channel, s.prop) == s.value for s in settings)


def apply(xfconf: Xfconf, settings: list[Setting], backup_path: Path) -> None:
    """Applique les réglages, après avoir sauvegardé les valeurs d'origine.

    Une sauvegarde existante n'est jamais remplacée : elle contient les valeurs
    d'avant la première installation, et non celles de grinrip.
    """
    if not backup_path.exists():
        backup = [{"channel": s.channel, "prop": s.prop, "value_type": s.value_type,
                   "value": xfconf.get(s.channel, s.prop)} for s in settings]
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        backup_path.write_text(json.dumps(backup, ensure_ascii=False, indent=2), encoding="utf-8")
    for setting in settings:
        xfconf.set(setting.channel, setting.prop, setting.value_type, setting.value)


def restore(xfconf: Xfconf, backup_path: Path) -> bool:
    """Restaure les valeurs sauvegardées ; renvoie False s'il n'y a pas de sauvegarde."""
    if not backup_path.exists():
        return False
    for saved in json.loads(backup_path.read_text(encoding="utf-8")):
        if saved["value"] is None:
            xfconf.reset(saved["channel"], saved["prop"])
        else:
            xfconf.set(saved["channel"], saved["prop"], saved["value_type"], saved["value"])
    backup_path.unlink()
    return True
