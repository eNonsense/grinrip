"""Conversion of three-letter language codes (DVD, HandBrake) into two-letter codes.

DVDs use ISO 639-2 (fra, eng), whereas the configuration and TMDb use
ISO 639-1 (fr, en). Both variants of ISO 639-2 are recognised:
terminological (fra, deu) and bibliographic (fre, ger).
"""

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


# Names shown by media players to name the tracks.
_NAMES = {
    "ar": "Arabe", "da": "Danois", "de": "Allemand", "el": "Grec", "en": "Anglais", "es": "Espagnol",
    "fi": "Finnois", "fr": "Français", "he": "Hébreu", "hi": "Hindi", "hu": "Hongrois", "it": "Italien",
    "ja": "Japonais", "ko": "Coréen", "nl": "Néerlandais", "no": "Norvégien", "pl": "Polonais",
    "pt": "Portugais", "ru": "Russe", "sv": "Suédois", "th": "Thaï", "tr": "Turc", "zh": "Chinois",
}


def language_name(code: str) -> str:
    """French name of the language ("Coréen"); otherwise, the code itself."""
    return _NAMES.get(code, code)


def known_languages() -> list[tuple[str, str]]:
    """Languages that have a French name, sorted by name: [("de", "Allemand"), …]."""
    return sorted(_NAMES.items(), key=lambda item: item[1])
