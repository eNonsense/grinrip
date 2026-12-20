"""Selection of the audio tracks and subtitles to keep, according to the rules of the brief.

The subtitle rules are in subtitles.py.

Pure logic: no external call.
"""

from dataclasses import dataclass

from grinrip.config.settings import Config
from grinrip.disc.scan import AudioTrack, Title
from grinrip.tracks.subtitles import SubtitleOutput, select_subtitles


@dataclass(frozen=True)
class TrackSelection:
    audio: tuple[AudioTrack, ...]  # the first one is the default track (original language)
    subtitles: tuple[SubtitleOutput, ...]  # only the forced track of the original language is default


def select_tracks(title: Title, original_language: str, config: Config) -> TrackSelection:
    audio = select_audio(title.audio, original_language, config.dub_language, config.fallback_language)
    subtitles = select_subtitles(
        title.subtitles, config.subtitle_languages, config.subtitle_hearing_impaired, config.subtitle_forced,
        audio_languages=[track.language for track in audio],
    )
    return TrackSelection(audio=tuple(audio), subtitles=tuple(subtitles))


def audio_languages(original_language: str, available: set[str], dub_language: str, fallback_language: str) -> list[str]:
    """Audio languages kept, in order.

    Original language first; then the dubbing language (fr), unless it is the original
    language; if it is not on the disc, the fallback language (en), unless it is the original language.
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
    """One track per kept language; neither commentary nor audio description.

    For each language, the first track in DVD order: the main soundtrack comes
    first, a later track of the same language is often an unflagged commentary
    (Easy Rider: an English 5.1 track, then a commentary in stereo). A 5.1
    track is converted to stereo by the encoding.
    """
    usable = [t for t in audio if not t.commentary and not t.audio_description]
    available = {t.language for t in usable}
    selected = []
    for language in audio_languages(original_language, available, dub_language, fallback_language):
        first = next((t for t in usable if t.language == language), None)
        if first is not None:
            selected.append(first)
    if not selected and audio:  # never a silent film: otherwise, the first track
        selected.append((usable or list(audio))[0])
    return selected
