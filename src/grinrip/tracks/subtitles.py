"""Selection of the subtitle tracks, including forced subtitles.

Forced subtitles: when a character speaks a language other than that of the
audio track, the DVD shows the translation automatically, even with subtitles
turned off. On the DVD, they are either images flagged as forced in the subtitle
track of the audio language, or a dedicated track, almost empty, flagged as
forced as a whole (Star Wars VI) or not flagged at all (Deadpool).
To keep this behaviour, a "(forced)" track is added for each audio language
kept; the one of the original language is enabled by default, so that it shows
by itself with the default audio track. A dedicated track flagged on the DVD is
taken as is, kept whole. Otherwise the track that carries them is first assumed
(select_subtitles), then set by HandBrake's search (apply_forced_search; see
forced_search.py): its choice is not trusted when the DVD flags a track, since
it may prefer a full track holding a single flagged image.

Pure logic: no external call.
"""

from dataclasses import dataclass, replace

from grinrip.disc.scan import SubtitleTrack
from grinrip.tracks.langcodes import UNDETERMINED


@dataclass(frozen=True)
class SubtitleOutput:
    """A subtitle track of the output file."""

    source: SubtitleTrack
    forced: bool = False  # forced subtitle track of an audio language, named "(forced)"
    forced_only: bool = False  # keep only the images of the source that are flagged as forced
    default: bool = False  # shown automatically during playback


@dataclass(frozen=True)
class ForcedTrack:
    """DVD track that carries the forced subtitles of a language, found by HandBrake."""

    number: int  # DVD track number (starting at 1)
    flagged_only: bool  # images flagged as forced in a full track; otherwise dedicated track, kept whole


def select_subtitles(
    subtitles: tuple[SubtitleTrack, ...],
    languages: tuple[str, ...],
    hearing_impaired: bool,
    forced: bool,
    audio_languages: list[str],
) -> list[SubtitleOutput]:
    """Order: normal ones per language, then SDH, then forced ones per audio language.

    Only the forced track of the original language (first audio language) is enabled by default.
    A DVD with no track in a wanted language keeps its first track of undetermined language, as a
    last resort (Mean Streets: a single track, French in fact, with no language declared).
    """
    usable = [t for t in subtitles if not t.commentary]
    outputs = [SubtitleOutput(t) for t in _per_language(usable, languages, _is_normal)]
    if hearing_impaired:
        outputs += [SubtitleOutput(t) for t in _per_language(usable, languages, lambda t: t.hearing_impaired)]
    if not any(t.language in languages for t in usable):
        outputs += [SubtitleOutput(t) for t in usable if t.language == UNDETERMINED][:1]
    if forced:
        for position, language in enumerate(audio_languages):
            source = forced_source(usable, language)
            if source:
                # A track flagged as forced as a whole has no flagged image: filtering them would empty it.
                outputs.append(SubtitleOutput(source, forced=True, forced_only=not source.forced,
                                              default=position == 0))
    return outputs


def needs_search(output: SubtitleOutput) -> bool:
    """True for a forced track whose source is only assumed: no track of its language is flagged on the DVD."""
    return output.forced and not output.source.forced


def apply_forced_search(outputs: list[SubtitleOutput], subtitles: tuple[SubtitleTrack, ...],
                        found: dict[str, ForcedTrack | None]) -> list[SubtitleOutput]:
    """Replace the assumed forced track of each searched language with the one found by HandBrake.

    If HandBrake found nothing for a language, its forced track is removed: it
    would be empty. Languages missing from `found` (not searched) keep the assumed track.
    A dedicated track found is no longer the full track of its language (see _not_twice).
    """
    result = []
    for output in outputs:
        language = output.source.language
        if not needs_search(output) or language not in found:
            result.append(output)
            continue
        track = found[language]
        source = next((t for t in subtitles if track and t.number == track.number), None)
        if track and source:
            result.append(replace(output, source=source, forced_only=track.flagged_only))
    return _not_twice(result, subtitles)


def _not_twice(outputs: list[SubtitleOutput], subtitles: tuple[SubtitleTrack, ...]) -> list[SubtitleOutput]:
    """The first track of a language, taken as its full track, may be the dedicated forced one
    (Le Sel de la Terre: the translation of the passages in Portuguese only): the full track
    becomes another normal track of the language, in the same format; without one, it is dropped.
    """
    dedicated = {o.source.number for o in outputs if o.forced and not o.forced_only}
    taken = {o.source.number for o in outputs}
    result = []
    for output in outputs:
        if output.forced or output.source.number not in dedicated:
            result.append(output)
            continue
        other = next((t for t in subtitles if t.number not in taken and t.language == output.source.language
                      and _is_normal(t) and not t.commentary and _format(t) == _format(output.source)), None)
        if other:
            result.append(replace(output, source=other))
    return result


def _format(track: SubtitleTrack) -> str:
    """"Wide Screen" in "Francais (Wide Screen) [VOBSUB]": a track in another format holds the same subtitles."""
    start, end = track.description.find("("), track.description.find(")")
    return track.description[start + 1:end] if 0 <= start < end else ""


def forced_source(subtitles: list[SubtitleTrack], language: str) -> SubtitleTrack | None:
    """Track from which to extract the forced subtitles of a language.

    A track entirely flagged as forced if the DVD has one; otherwise the normal
    track of this language, of which only the forced images will be kept.
    """
    in_language = [t for t in subtitles if t.language == language]
    for is_kind in (lambda t: t.forced, _is_normal, lambda t: t.hearing_impaired):
        match = next((t for t in in_language if is_kind(t)), None)
        if match:
            return match
    return None


def _is_normal(track: SubtitleTrack) -> bool:
    return not track.hearing_impaired and not track.forced


def _per_language(subtitles: list[SubtitleTrack], languages: tuple[str, ...], is_kind) -> list[SubtitleTrack]:
    """First track of the wanted kind for each language, in the order of the languages."""
    selected = []
    for language in languages:
        match = next((t for t in subtitles if t.language == language and is_kind(t)), None)
        if match:
            selected.append(match)
    return selected
