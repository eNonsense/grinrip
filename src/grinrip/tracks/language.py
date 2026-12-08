"""Choice of the original language of the film, according to the rules of the brief.

Pure logic: the TMDb search is done elsewhere, its result is passed here.
"""

from grinrip.disc.scan import AudioTrack
from grinrip.tracks.langcodes import UNDETERMINED


def candidate_languages(audio: tuple[AudioTrack, ...]) -> list[str]:
    """Languages of the main tracks of the disc (neither commentary nor audio description), in order."""
    languages = [t.language for t in audio if not t.commentary and not t.audio_description]
    return list(dict.fromkeys(languages))


def original_language(
    audio: tuple[AudioTrack, ...],
    tmdb_language: str | None,
    dub_language: str,
    fallback_language: str,
) -> str:
    """Return the original language: TMDb's if it is on the disc, otherwise a deduction from the tracks.

    Deduction: a language other than the dubbing language (fr) and the fallback
    language (en) is the original language; otherwise the fallback language;
    otherwise the dubbing language; otherwise the language of the first track.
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
