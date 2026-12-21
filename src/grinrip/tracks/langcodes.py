"""Conversion of three-letter language codes (DVD, HandBrake) into two-letter codes.

DVDs use ISO 639-2 (fra, eng), whereas the configuration and TMDb use
ISO 639-1 (fr, en). Both variants of ISO 639-2 are recognised:
terminological (fra, deu) and bibliographic (fre, ger).
"""

from grinrip.i18n import N_, _

UNDETERMINED = "und"

_TWO_LETTER = {
    "ara": "ar", "bul": "bg", "cat": "ca", "ces": "cs", "cze": "cs", "chi": "zh", "zho": "zh",
    "dan": "da", "deu": "de", "ger": "de", "ell": "el", "gre": "el", "eng": "en", "est": "et",
    "fin": "fi", "fra": "fr", "fre": "fr", "heb": "he", "hin": "hi", "hrv": "hr", "hun": "hu",
    "ice": "is", "isl": "is", "ita": "it", "jpn": "ja", "kor": "ko", "lav": "lv", "lit": "lt",
    "nld": "nl", "dut": "nl", "nor": "no", "pol": "pl", "por": "pt", "ron": "ro", "rum": "ro",
    "rus": "ru", "slk": "sk", "slo": "sk", "slv": "sl", "spa": "es", "srp": "sr", "swe": "sv",
    "tha": "th", "tur": "tr", "ukr": "uk", "vie": "vi",
}


def to_two_letter(code: str) -> str:
    """Return the two-letter code; an unknown code is returned as is, in lower case.

    An empty code or "und" (language not specified on the DVD) gives "und".
    """
    code = code.strip().lower()
    if not code or code == UNDETERMINED:
        return UNDETERMINED
    if len(code) == 2:
        return code
    return _TWO_LETTER.get(code, code)


# Names of the tracks in media players and of the languages in the configuration editor;
# translated into the user's language when they are shown.
_NAMES = {
    "ar": N_("Arabic"), "da": N_("Danish"), "de": N_("German"), "el": N_("Greek"), "en": N_("English"),
    "es": N_("Spanish"), "fi": N_("Finnish"), "fr": N_("French"), "he": N_("Hebrew"), "hi": N_("Hindi"),
    "hu": N_("Hungarian"), "it": N_("Italian"), "ja": N_("Japanese"), "ko": N_("Korean"), "nl": N_("Dutch"),
    "no": N_("Norwegian"), "pl": N_("Polish"), "pt": N_("Portuguese"), "ru": N_("Russian"), "sv": N_("Swedish"),
    "th": N_("Thai"), "tr": N_("Turkish"), "zh": N_("Chinese"),
}


def language_name(code: str) -> str:
    """Name of the language in the user's language ("Korean"); otherwise, the code itself.

    A language not declared on the DVD ("und") is named "Unknown language".
    """
    if code == UNDETERMINED:
        return _("Unknown language")
    name = _NAMES.get(code)
    return _(name) if name else code


def known_languages() -> list[tuple[str, str]]:
    """Languages that have a name, with their name in the user's language, sorted by it: [("de", "German"), …]."""
    return sorted(((code, _(name)) for code, name in _NAMES.items()), key=lambda item: item[1])
