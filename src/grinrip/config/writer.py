"""Modification en place de ~/.grinrip_config, pour l'éditeur de configuration.

Seules les lignes des réglages modifiés changent : commentaires, ordre, lignes
vides et réglages ajoutés à la main restent identiques. Le nouveau texte est
validé avant toute écriture, l'ancien fichier est sauvegardé, et l'écriture
passe par un fichier temporaire renommé : jamais de fichier à moitié écrit.
"""

import os
import re
import tempfile
from pathlib import Path

from grinrip.config.settings import Config, parse_config
from grinrip.config.template import DEFAULT_CONFIG_TEXT

# Réglages à changer : (section, clé) → valeur, telle qu'elle s'écrit dans le fichier.
Changes = dict[tuple[str, str], str]

SECTION_LINE = re.compile(r"^\s*\[(?P<name>[^\]]+)\]\s*$")
SETTING_LINE = re.compile(r"^(?P<key>[^#;\s\[][^=:]*?)(?P<separator>\s*[=:])\s*(?P<value>.*?)\s*$")


def backup_path(path: Path) -> Path:
    return path.with_name(path.name + ".bak")


def update_config_text(text: str, changes: Changes) -> str:
    """Nouveau texte du fichier, avec les valeurs de `changes`.

    Un réglage absent est ajouté à la fin de sa section ; une section absente,
    à la fin du fichier.
    """
    lines = text.splitlines(keepends=True)
    pending = {(section.lower(), key.lower()): (key, value) for (section, key), value in changes.items()}
    section_ends: dict[str, int] = {}  # section → index de sa dernière ligne de réglage (ou de son en-tête)
    section = ""
    for index, line in enumerate(lines):
        header = SECTION_LINE.match(line)
        if header:
            section = header["name"].strip().lower()
            section_ends[section] = index
            continue
        setting = SETTING_LINE.match(line)
        if setting and section:
            section_ends[section] = index
            change = pending.pop((section, setting["key"].strip().lower()), None)
            if change is not None and change[1] != setting["value"]:
                lines[index] = _setting_line(setting["key"], change[1], setting["separator"], _ending(line))
    return "".join(_add_missing(lines, section_ends, pending))


def save_config(path: Path, changes: Changes) -> Config:
    """Enregistre `changes` dans `path` et renvoie la configuration obtenue.

    Lève ConfigError, sans rien écrire, si le résultat n'est pas valide. Un
    fichier absent est créé à partir du modèle par défaut, commentaires compris.
    """
    old_text = path.read_text(encoding="utf-8") if path.exists() else DEFAULT_CONFIG_TEXT
    new_text = update_config_text(old_text, changes)
    config = parse_config(new_text, path)
    if path.exists() and new_text == old_text:
        return config
    if path.exists():
        _write_atomically(backup_path(path), old_text, path.stat().st_mode)
    _write_atomically(path, new_text, path.stat().st_mode if path.exists() else 0o644)
    return config


def _setting_line(key: str, value: str, separator: str = " =", ending: str = "\n") -> str:
    return f"{key}{separator}{' ' if value else ''}{value}{ending}"


def _ending(line: str) -> str:
    return line[len(line.rstrip("\r\n")):] or "\n"


def _add_missing(lines: list[str], section_ends: dict[str, int], pending: dict) -> list[str]:
    """Ajoute les réglages restants : à la fin de leur section, sinon dans une nouvelle section."""
    insertions: dict[int, list[str]] = {}
    new_sections: dict[str, list[str]] = {}
    for (section, _), (key, value) in pending.items():
        added = [*template_comment(section, key), _setting_line(key, value)]
        if section in section_ends:
            insertions.setdefault(section_ends[section], []).extend(added)
        else:
            new_sections.setdefault(section, []).extend(added)
    result: list[str] = []
    for index, line in enumerate(lines):
        result.append(line)
        if index in insertions:
            if not line.endswith("\n"):
                result[-1] = line + "\n"
            result.extend(insertions[index])
    if new_sections and result and not result[-1].endswith("\n"):
        result[-1] += "\n"
    for section, settings in new_sections.items():
        result.extend(["\n" if result else "", f"[{section}]\n", *settings])
    return result


def template_comment(section: str, key: str) -> list[str]:
    """Lignes de commentaire qui précèdent ce réglage dans le modèle par défaut."""
    comments: list[str] = []
    current = ""
    for line in DEFAULT_CONFIG_TEXT.splitlines(keepends=True):
        header = SECTION_LINE.match(line)
        setting = SETTING_LINE.match(line)
        if header:
            current, comments = header["name"].strip().lower(), []
        elif line.lstrip().startswith("#"):
            comments.append(line)
        elif setting and current == section.lower() and setting["key"].strip().lower() == key.lower():
            return comments
        else:
            comments = []
    return []


def _write_atomically(path: Path, text: str, mode: int) -> None:
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        os.chmod(temporary, mode & 0o777)
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
