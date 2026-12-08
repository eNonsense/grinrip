"""Translation of the application messages, with gettext.

Messages are written in English in the code and wrapped in `_()` (or
`ngettext()` when they depend on a number). Constants defined when a module is
imported are only marked with `N_()` and translated with `_()` where they are
shown, so that the language can be chosen after the import.

The language follows the system's (LANGUAGE, LC_ALL, LC_MESSAGES, LANG). The
translations come from the project's `po/` folder when grinrip runs from the
sources (the .po file is compiled in memory, so there is nothing to build), and
from /usr/share/locale once the package is installed.
"""

import gettext
import io
import os
from collections.abc import Mapping
from pathlib import Path

from grinrip.po_file import compile_po

DOMAIN = "grinrip"
SOURCE_PO_DIR = Path(__file__).resolve().parents[2] / "po"
LANGUAGE_VARIABLES = ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG")

_current: gettext.NullTranslations | None = None


def _(message: str) -> str:
    """The message in the user's language."""
    return translations().gettext(message)


def ngettext(singular: str, plural: str, count: int) -> str:
    """The singular or plural form of the message, in the user's language."""
    return translations().ngettext(singular, plural, count)


def N_(message: str) -> str:
    """Marks a message to translate later with `_()`; returns it unchanged."""
    return message


def translations() -> gettext.NullTranslations:
    global _current
    if _current is None:
        _current = load_translations(requested_languages(os.environ))
    return _current


def use_language(language: str) -> None:
    """Chooses the language explicitly ("C" or "en": the English of the code)."""
    global _current
    _current = load_translations([language])


def requested_languages(environ: Mapping[str, str]) -> list[str]:
    """Languages asked by the environment, by order of preference, as gettext reads them."""
    for variable in LANGUAGE_VARIABLES:
        value = environ.get(variable, "")
        if value:
            return [language for language in value.split(":") if language]
    return []


def candidates(languages: list[str]) -> list[str]:
    """Names of .po files to try: "fr_FR.UTF-8" gives "fr_FR", then "fr"."""
    names: list[str] = []
    for language in languages:
        base = language.split(".")[0].split("@")[0]
        for name in (base, base.split("_")[0]):
            if name and name not in names:
                names.append(name)
    return names


def load_translations(languages: list[str], po_dir: Path = SOURCE_PO_DIR,
                      locale_dir: Path | None = None) -> gettext.NullTranslations:
    """Translations for the first available language; none (English) if there is none.

    "C" and "POSIX" mean no translation, like for gettext.
    """
    names = []
    for name in candidates(languages):
        if name in ("C", "POSIX"):
            break
        names.append(name)
    for name in names:
        po_path = po_dir / f"{name}.po"
        if po_path.exists():
            return gettext.GNUTranslations(io.BytesIO(compile_po(po_path.read_text(encoding="utf-8"))))
    if names:
        try:
            return gettext.translation(DOMAIN, localedir=locale_dir, languages=names)
        except OSError:
            pass
    return gettext.NullTranslations()
