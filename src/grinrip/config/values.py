"""Typed reading of the configuration file values, with clear error messages.

Each function raises ValueError with a message meant for the user.
"""

import configparser

from grinrip.i18n import _


def get_int(parser: configparser.ConfigParser, section: str, key: str) -> int:
    try:
        return parser.getint(section, key)
    except ValueError:
        raise ValueError(_("[{section}] {key} must be a whole number.").format(section=section, key=key)) from None


def get_positive_int(parser: configparser.ConfigParser, section: str, key: str) -> int:
    value = get_int(parser, section, key)
    if value <= 0:
        raise ValueError(_("[{section}] {key} must be a positive number.").format(section=section, key=key))
    return value


def get_choice(parser: configparser.ConfigParser, section: str, key: str, choices: tuple[str, ...]) -> str:
    value = parser.get(section, key).strip().lower()
    if value not in choices:
        raise ValueError(_("[{section}] {key} must be one of: {choices}.").format(
            section=section, key=key, choices=", ".join(choices)))
    return value


def get_bool(parser: configparser.ConfigParser, section: str, key: str) -> bool:
    try:
        return parser.getboolean(section, key)
    except ValueError:
        raise ValueError(_("[{section}] {key} must be yes or no.").format(section=section, key=key)) from None


def get_language(parser: configparser.ConfigParser, section: str, key: str) -> str:
    code = parser.get(section, key).strip().lower()
    if len(code) != 2 or not code.isalpha():
        raise ValueError(_("[{section}] {key} must be a two-letter language code.").format(section=section, key=key))
    return code


def get_languages(parser: configparser.ConfigParser, section: str, key: str) -> tuple[str, ...]:
    codes = tuple(code.strip().lower() for code in parser.get(section, key).split(",") if code.strip())
    for code in codes:
        if len(code) != 2 or not code.isalpha():
            raise ValueError(_("[{section}] {key}: \"{code}\" is not a two-letter language code.").format(
                section=section, key=key, code=code))
    return codes


def get_port(parser: configparser.ConfigParser, section: str, key: str) -> int | None:
    """Optional network port: empty gives None."""
    text = parser.get(section, key, fallback="").strip()
    if not text:
        return None
    if not text.isdigit() or not 1 <= int(text) <= 65535:
        raise ValueError(_("[{section}] {key} must be empty or a port number (1 to 65535).").format(
            section=section, key=key))
    return int(text)
