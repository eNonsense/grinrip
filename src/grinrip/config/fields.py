"""Description des réglages de ~/.grinrip_config pour l'éditeur de configuration.

Pour chaque réglage : libellé, explication (reprise des commentaires du modèle),
type de champ et conversion entre la valeur du champ et le texte du fichier.
Logique pure, sans GTK.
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
    FOLDER = "dossier"
    NUMBER = "nombre"
    CHOICE = "liste"
    SWITCH = "oui/non"
    LANGUAGE = "langue"
    LANGUAGES = "langues"
    TEXT = "texte"
    SECRET = "texte masqué"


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
    placeholder: str = ""  # texte grisé d'un champ vide

    @property
    def help(self) -> str:
        """Explication du réglage : les commentaires qui le précèdent dans le modèle."""
        text = " ".join(line.strip().lstrip("#").strip() for line in template_comment(self.section, self.key))
        return text.replace(" (yes / no)", "")  # sans objet pour un interrupteur

    def to_text(self, value: object) -> str:
        """Valeur du champ → texte à écrire dans le fichier."""
        if self.kind is Kind.SWITCH:
            return YES if value else NO
        if self.kind is Kind.LANGUAGES:
            return ", ".join(value)  # type: ignore[arg-type]
        return str(value).strip()

    def from_text(self, text: str) -> object:
        """Texte du fichier → valeur du champ (lève ValueError si le texte ne convient pas)."""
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


# Onglets de l'éditeur, dans l'ordre : section → titre.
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
    """Texte de chaque réglage : celui du fichier, ou la valeur par défaut s'il en est absent.

    Lève configparser.Error si le fichier est illisible.
    """
    parser = configparser.ConfigParser(interpolation=None)
    parser.read_string(DEFAULT_CONFIG_TEXT)
    if path.exists():
        parser.read_string(path.read_text(encoding="utf-8"), source=str(path))
    return {(f.section, f.key): parser.get(f.section, f.key, fallback="").strip() for f in FIELDS}


def changes_between(original: dict[tuple[str, str], str], edited: dict[tuple[str, str], str]) -> Changes:
    """Réglages dont le texte a changé dans l'éditeur, à enregistrer avec config/writer.py."""
    return {key: text for key, text in edited.items() if text != original.get(key)}


def transfer_settings(texts: dict[tuple[str, str], str]) -> TransferSettings:
    """Réglages de copie saisis dans l'éditeur, pour tester le disque réseau avant d'enregistrer."""
    return TransferSettings(
        enabled=True,
        method=texts[("transfer", "method")].strip().lower(),
        host=texts[("transfer", "host")].strip(),
        remote_path=texts[("transfer", "remote_path")].strip(),
        port=int(port) if (port := texts[("transfer", "port")].strip()).isdigit() else None,
    )
