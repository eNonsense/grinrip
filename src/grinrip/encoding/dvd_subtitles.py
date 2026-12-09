"""Subtitle tracks of the film, from the units read on the DVD: VobSub files to add with mkvmerge.

Each subtitle track kept (selection.py) comes from a DVD stream (ifo.py
gives the stream of each HandBrake track). Empty units are skipped; a
"(forced)" track taken from a full track keeps only the images flagged as
forced. A track left without any unit is not added.
"""

import logging
from pathlib import Path

from grinrip.disc.ifo import TitleLayout
from grinrip.disc.spu import is_empty, is_forced
from grinrip.disc.vob_subtitles import SubtitleUnit
from grinrip.encoding.mux import SubtitleFile
from grinrip.encoding.vobsub import write_vobsub
from grinrip.i18n import _
from grinrip.tracks.langcodes import language_name
from grinrip.tracks.selection import TrackSelection
from grinrip.tracks.subtitles import SubtitleOutput

logger = logging.getLogger("grinrip")


def dvd_stream(output: SubtitleOutput, layout: TitleLayout) -> int | None:
    """DVD stream of the track (HandBrake numbers its tracks from 1); None if the IFO does not list it."""
    number = output.source.number
    return layout.subtitle_streams[number - 1] if 1 <= number <= len(layout.subtitle_streams) else None


def wanted_streams(selection: TrackSelection, layout: TitleLayout) -> set[int]:
    streams = {dvd_stream(output, layout) for output in selection.subtitles}
    return {stream for stream in streams if stream is not None}


def write_subtitle_files(selection: TrackSelection, layout: TitleLayout, units: dict[int, list[SubtitleUnit]],
                         folder: Path) -> list[SubtitleFile]:
    """Write the .idx and .sub files of each track into `folder`; return them in the order of the selection."""
    folder.mkdir(parents=True, exist_ok=True)
    files = []
    for position, output in enumerate(selection.subtitles, start=1):
        stream = dvd_stream(output, layout)
        kept = [unit for unit in units.get(stream, []) if _shown(unit, output)] if stream is not None else []
        logger.info("Subtitles %s: %d read from the DVD (stream %s)", subtitle_name(output), len(kept), stream)
        if not kept:
            continue
        vobsub = write_vobsub(kept, layout.palette, layout.height, output.source.language)
        idx = folder / f"subtitles_{position}.idx"
        idx.write_text(vobsub.idx, encoding="utf-8")
        idx.with_suffix(".sub").write_bytes(vobsub.sub)
        files.append(SubtitleFile(idx, subtitle_name(output), output.source.language, output.default, output.forced))
    return files


def _shown(unit: SubtitleUnit, output: SubtitleOutput) -> bool:
    if is_empty(unit.data):
        return False
    return is_forced(unit.data) if output.forced_only else True


def subtitle_name(output: SubtitleOutput) -> str:
    """Name of the track in media players, in the user's language: "French", "English (SDH)", "Korean (forced)"."""
    name = language_name(output.source.language)
    if output.forced:
        return _("{language} (forced)").format(language=name)
    if output.source.hearing_impaired:
        return _("{language} (SDH)").format(language=name)
    return name
