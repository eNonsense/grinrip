"""Choix de la langue d'origine (VO) du film, selon les règles du brief.

Logique pure : la recherche TMDb est faite ailleurs, son résultat est passé ici.
"""

from grinrip.disc.scan import AudioTrack
from grinrip.tracks.langcodes import UNDETERMINED


def candidate_languages(audio: tuple[AudioTrack, ...]) -> list[str]:
    """Langues des pistes principales du disque (ni commentaires, ni audiodescription), dans l'ordre."""
    languages = [t.language for t in audio if not t.commentary and not t.audio_description]
    return list(dict.fromkeys(languages))


def original_language(
    audio: tuple[AudioTrack, ...],
    tmdb_language: str | None,
    dub_language: str,
    fallback_language: str,
) -> str:
    """Renvoie la VO : celle de TMDb si elle est sur le disque, sinon une déduction depuis les pistes.

    Déduction : une langue autre que la langue de doublage (fr) et la langue de
    repli (en) est la VO ; sinon la langue de repli ; sinon la langue de doublage ;
    sinon la langue de la première piste.
    """
    languages = candidate_languages(audio)
    if tmdb_language and tmdb_language in languages:
        return tmdb_language
    known = [language for language in languages if language != UNDETERMINED]
    for language in known:
        if language not in (dub_language, fallback_language):
            return language
    for language in (fallback_language, dub_language):
        if language in known:
            return language
    if languages:
        return languages[0]
    return audio[0].language if audio else UNDETERMINED
