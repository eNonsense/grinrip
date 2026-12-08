"""Lecture typée des valeurs du fichier de configuration, avec messages d'erreur clairs.

Chaque fonction lève ValueError avec un message destiné à l'utilisateur.
"""

import configparser


def get_int(parser: configparser.ConfigParser, section: str, key: str) -> int:
    try:
        return parser.getint(section, key)
    except ValueError:
        raise ValueError(f"[{section}] {key} doit être un nombre entier.") from None


def get_positive_int(parser: configparser.ConfigParser, section: str, key: str) -> int:
    value = get_int(parser, section, key)
    if value <= 0:
        raise ValueError(f"[{section}] {key} doit être un nombre positif.")
    return value


def get_choice(parser: configparser.ConfigParser, section: str, key: str, choices: tuple[str, ...]) -> str:
    value = parser.get(section, key).strip().lower()
    if value not in choices:
        raise ValueError(f"[{section}] {key} doit valoir : {', '.join(choices)}.")
    return value


def get_bool(parser: configparser.ConfigParser, section: str, key: str) -> bool:
    try:
        return parser.getboolean(section, key)
    except ValueError:
        raise ValueError(f"[{section}] {key} doit valoir yes ou no.") from None


def get_language(parser: configparser.ConfigParser, section: str, key: str) -> str:
    code = parser.get(section, key).strip().lower()
    if len(code) != 2 or not code.isalpha():
        raise ValueError(f"[{section}] {key} doit être un code de langue à deux lettres.")
    return code


def get_languages(parser: configparser.ConfigParser, section: str, key: str) -> tuple[str, ...]:
    codes = tuple(code.strip().lower() for code in parser.get(section, key).split(",") if code.strip())
    for code in codes:
        if len(code) != 2 or not code.isalpha():
            raise ValueError(f"[{section}] {key} : « {code} » n'est pas un code de langue à deux lettres.")
    return codes


def get_port(parser: configparser.ConfigParser, section: str, key: str) -> int | None:
    """Port réseau facultatif : vide donne None."""
    text = parser.get(section, key, fallback="").strip()
    if not text:
        return None
    if not text.isdigit() or not 1 <= int(text) <= 65535:
        raise ValueError(f"[{section}] {key} doit être vide ou un numéro de port (1 à 65535).")
    return int(text)
