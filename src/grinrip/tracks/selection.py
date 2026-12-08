"""Sélection des pistes audio et sous-titres à garder, selon les règles du brief.

Les règles des sous-titres sont dans subtitles.py.

Logique pure : aucun appel externe.
"""

from dataclasses import dataclass

from grinrip.config.settings import Config
from grinrip.disc.scan import AudioTrack, Title
from grinrip.tracks.subtitles import SubtitleOutput, select_subtitles


@dataclass(frozen=True)
class TrackSelection:
    audio: tuple[AudioTrack, ...]  # la première est la piste par défaut (VO)
    subtitles: tuple[SubtitleOutput, ...]  # seule la piste forcée de la VO est par défaut


def select_tracks(title: Title, original_language: str, config: Config) -> TrackSelection:
    audio = select_audio(title.audio, original_language, config.dub_language, config.fallback_language)
    subtitles = select_subtitles(
        title.subtitles, config.subtitle_languages, config.subtitle_hearing_impaired, config.subtitle_forced,
        audio_languages=[track.language for track in audio],
    )
    return TrackSelection(audio=tuple(audio), subtitles=tuple(subtitles))


def audio_languages(original_language: str, available: set[str], dub_language: str, fallback_language: str) -> list[str]:
    """Langues audio gardées, dans l'ordre.

    VO en premier ; puis la langue de doublage (fr), sauf si c'est la VO ;
    si elle n'est pas sur le disque, la langue de repli (en), sauf si c'est la VO.
    """
    languages = [original_language]
    if original_language == dub_language:
        return languages
    second = dub_language if dub_language in available else fallback_language
    if second in available and second != original_language:
        languages.append(second)
    return languages


def select_audio(
    audio: tuple[AudioTrack, ...], original_language: str, dub_language: str, fallback_language: str,
) -> list[AudioTrack]:
    """Une piste par langue gardée ; ni commentaire, ni audiodescription.

    Pour chaque langue, une piste stéréo est préférée ; une piste 5.1 n'est
    prise que si c'est la seule de sa langue (elle sera convertie en stéréo).
    """
    usable = [t for t in audio if not t.commentary and not t.audio_description]
    available = {t.language for t in usable}
    selected = []
    for language in audio_languages(original_language, available, dub_language, fallback_language):
        candidates = [t for t in usable if t.language == language]
        stereo = [t for t in candidates if not t.is_surround]
        if stereo or candidates:
            selected.append((stereo or candidates)[0])
    if not selected and audio:  # jamais de film muet : à défaut, la première piste
        selected.append((usable or list(audio))[0])
    return selected
