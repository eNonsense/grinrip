"""Conversion des codes de langue à trois lettres (DVD, HandBrake) en codes à deux lettres.

Les DVD utilisent l'ISO 639-2 (fra, eng), alors que la configuration et TMDb
utilisent l'ISO 639-1 (fr, en). Les deux variantes de l'ISO 639-2 sont
reconnues : terminologique (fra, deu) et bibliographique (fre, ger).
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
    """Renvoie le code à deux lettres ; un code inconnu est renvoyé tel quel, en minuscules.

    Un code vide ou « und » (langue non précisée sur le DVD) donne « und ».
    """
    code = code.strip().lower()
    if not code or code == UNDETERMINED:
        return UNDETERMINED
    if len(code) == 2:
        return code
    return _TWO_LETTER.get(code, code)


# Noms affichés par les lecteurs pour nommer les pistes.
_NAMES = {
    "ar": "Arabe", "da": "Danois", "de": "Allemand", "el": "Grec", "en": "Anglais", "es": "Espagnol",
    "fi": "Finnois", "fr": "Français", "he": "Hébreu", "hi": "Hindi", "hu": "Hongrois", "it": "Italien",
    "ja": "Japonais", "ko": "Coréen", "nl": "Néerlandais", "no": "Norvégien", "pl": "Polonais",
    "pt": "Portugais", "ru": "Russe", "sv": "Suédois", "th": "Thaï", "tr": "Turc", "zh": "Chinois",
}


def language_name(code: str) -> str:
    """Nom français de la langue (« Coréen ») ; à défaut, le code lui-même."""
    return _NAMES.get(code, code)


def known_languages() -> list[tuple[str, str]]:
    """Langues ayant un nom français, triées par nom : [(« de », « Allemand »), …]."""
    return sorted(_NAMES.items(), key=lambda item: item[1])
