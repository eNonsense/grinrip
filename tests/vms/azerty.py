"""Keys of the French AZERTY keyboard of the test VMs, as QEMU key codes (qcodes).

QEMU sends physical keys, named after the QWERTY layout; the VMs are installed
with the French layout, so a text is typed key by key through this table.
"""

from __future__ import annotations

SHIFT = "shift"
ALTGR = "alt_r"

# Character: the keys pressed together, modifiers first.
_SPECIAL: dict[str, list[str]] = {
    " ": ["spc"], "\n": ["ret"], "\t": ["tab"],
    "&": ["1"], "é": ["2"], '"': ["3"], "'": ["4"], "(": ["5"],
    "-": ["6"], "è": ["7"], "_": ["8"], "ç": ["9"], "à": ["0"],
    ")": ["minus"], "=": ["equal"], "°": [SHIFT, "minus"], "+": [SHIFT, "equal"],
    ",": ["m"], ";": ["comma"], ":": ["dot"], "!": ["slash"],
    "?": [SHIFT, "m"], ".": [SHIFT, "comma"], "/": [SHIFT, "dot"], "§": [SHIFT, "slash"],
    "ù": ["apostrophe"], "%": [SHIFT, "apostrophe"], "*": ["backslash"], "µ": [SHIFT, "backslash"],
    "$": ["bracket_right"], "£": [SHIFT, "bracket_right"],
    "<": ["less"], ">": [SHIFT, "less"],
    "~": [ALTGR, "2"], "#": [ALTGR, "3"], "{": [ALTGR, "4"], "[": [ALTGR, "5"], "|": [ALTGR, "6"],
    "`": [ALTGR, "7"], "\\": [ALTGR, "8"], "@": [ALTGR, "0"], "]": [ALTGR, "minus"], "}": [ALTGR, "equal"],
    "€": [ALTGR, "e"],
}

# Letters whose key differs from QWERTY (the others are at the same place).
_LETTERS = {"a": "q", "q": "a", "z": "w", "w": "z", "m": "semicolon"}


def keys_for(character: str) -> list[str]:
    """The qcodes to press together to type the character; ValueError if the table lacks it."""
    if character in _SPECIAL:
        return list(_SPECIAL[character])
    if character.isascii() and character.isdigit():
        return [SHIFT, character]
    if character.isascii() and character.isalpha():
        key = _LETTERS.get(character.lower(), character.lower())
        return [SHIFT, key] if character.isupper() else [key]
    raise ValueError(f"no AZERTY key for {character!r}")
