"""Description of the ~/.grinrip_config settings for the configuration editor.

For each setting: label, explanation (taken from the template's comments),
field type and conversion between the field value and the file text.
Pure logic, no GTK.
"""

import configparser
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from grinrip.config.settings import ENCODER_PRESETS, TRANSFER_METHODS, TransferSettings
from grinrip.config.template import DEFAULT_CONFIG_TEXT
from grinrip.config.writer import Changes, template_comment

YES, NO = "yes", "no"


class Kind(Enum):
    FOLDER = "folder"
    NUMBER = "number"
    CHOICE = "list"
    SWITCH = "yes/no"
    LANGUAGE = "language"
    LANGUAGES = "languages"
    TEXT = "text"
    SECRET = "hidden text"


@dataclass(frozen=True)
class Field:
    section: str
    key: str
    label: str
    kind: Kind
    choices: tuple[str, ...] = ()
    unit: str = ""
    minimum: int = 1
    maximum: int = 999
    placeholder: str = ""  # greyed text of an empty field

    @property
    def help(self) -> str:
        """Explanation of the setting: the comments that precede it in the template."""
        text = " ".join(line.strip().lstrip("#").strip() for line in template_comment(self.section, self.key))
        return text.replace(" (yes / no)", "")  # irrelevant for a switch

    def to_text(self, value: object) -> str:
        """Field value → text to write into the file."""
        if self.kind is Kind.SWITCH:
            return YES if value else NO
        if self.kind is Kind.LANGUAGES:
            return ", ".join(value)  # type: ignore[arg-type]
        return str(value).strip()

    def from_text(self, text: str) -> object:
        """File text → field value (raises ValueError if the text is not suitable)."""
        text = text.strip()
        if self.kind is Kind.SWITCH:
            states = configparser.ConfigParser.BOOLEAN_STATES
            if text and text.lower() not in states:
                raise ValueError(f"« {text} » n'est ni yes ni no.")
            return states.get(text.lower(), False)
        if self.kind is Kind.NUMBER:
            return int(text)
        if self.kind is Kind.LANGUAGES:
            return tuple(code.strip().lower() for code in text.split(",") if code.strip())
        if self.kind in (Kind.LANGUAGE, Kind.CHOICE):
            return text.lower()
        return text


# Editor tabs, in order: section → title.
SECTIONS = {
    "general": "Général",
    "encoding": "Encodage",
    "audio": "Audio",
    "subtitles": "Sous-titres",
    "tmdb": "TMDb",
    "transfer": "Copie réseau",
}

FIELDS = (
    Field("general", "destination", "Dossier des films", Kind.FOLDER),
    Field("general", "dialog_timeout", "Délai de la question", Kind.NUMBER, unit="s", maximum=600),
    Field("general", "episode_min_minutes", "Durée minimale d'un épisode", Kind.NUMBER, unit="min", maximum=300),
    Field("general", "open_destination", "Ouvrir le dossier des films à la fin", Kind.SWITCH),
    Field("encoding", "preset", "Preset HandBrake", Kind.TEXT),
    Field("encoding", "encoder_preset", "Vitesse de l'encodeur", Kind.CHOICE, choices=ENCODER_PRESETS),
    Field("audio", "dub_language", "Langue de doublage", Kind.LANGUAGE),
    Field("audio", "fallback_language", "Langue de repli", Kind.LANGUAGE),
    Field("subtitles", "languages", "Langues des sous-titres", Kind.LANGUAGES,
          placeholder="codes à deux lettres, séparés par des virgules : fr, en"),
    Field("subtitles", "hearing_impaired", "Sous-titres pour sourds et malentendants", Kind.SWITCH),
    Field("subtitles", "forced", "Sous-titres forcés", Kind.SWITCH),
    Field("tmdb", "api_key", "Clé API TMDb", Kind.SECRET),
    Field("transfer", "enabled", "Copier les films sur le disque réseau", Kind.SWITCH),
    Field("transfer", "method", "Méthode de copie", Kind.CHOICE, choices=TRANSFER_METHODS),
    Field("transfer", "host", "Serveur", Kind.TEXT),
    Field("transfer", "port", "Port", Kind.TEXT, placeholder="22, ou celui de ~/.ssh/config"),
    Field("transfer", "remote_path", "Dossier sur le serveur", Kind.TEXT),
)


def fields_of(section: str) -> list[Field]:
    return [field for field in FIELDS if field.section == section]


def current_texts(path: Path) -> dict[tuple[str, str], str]:
    """Text of each setting: the one in the file, or the default value if it is missing there.

    Raises configparser.Error if the file is unreadable.
    """
    parser = configparser.ConfigParser(interpolation=None)
    parser.read_string(DEFAULT_CONFIG_TEXT)
    if path.exists():
        parser.read_string(path.read_text(encoding="utf-8"), source=str(path))
    return {(f.section, f.key): parser.get(f.section, f.key, fallback="").strip() for f in FIELDS}


def changes_between(original: dict[tuple[str, str], str], edited: dict[tuple[str, str], str]) -> Changes:
    """Settings whose text changed in the editor, to save with config/writer.py."""
    return {key: text for key, text in edited.items() if text != original.get(key)}


def transfer_settings(texts: dict[tuple[str, str], str]) -> TransferSettings:
    """Copy settings typed in the editor, to check the network disk before saving."""
    return TransferSettings(
        enabled=True,
        method=texts[("transfer", "method")].strip().lower(),
        host=texts[("transfer", "host")].strip(),
        remote_path=texts[("transfer", "remote_path")].strip(),
        port=int(port) if (port := texts[("transfer", "port")].strip()).isdigit() else None,
    )
