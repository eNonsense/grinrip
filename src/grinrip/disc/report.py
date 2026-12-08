"""scan command: print the titles of the DVD, those that would be ripped, and their tracks."""

from collections.abc import Callable
from pathlib import Path

from grinrip.config.settings import ConfigError, load_config
from grinrip.disc.scan import AudioTrack, ScanError, ScanResult, SubtitleTrack, Title, scan_disc
from grinrip.disc.titles import select_titles


def run_scan(mount_point: Path, config_path: Path, out: Callable[[str], None] = print) -> int:
    try:
        config = load_config(config_path)
        scan = scan_disc(mount_point)
    except (ConfigError, ScanError) as error:
        out(f"Analyse impossible : {error}")
        return 1
    for line in describe(scan, select_titles(scan, config.episode_min_minutes)):
        out(line)
    return 0


def describe(scan: ScanResult, selected: list[Title]) -> list[str]:
    kind = f"DVD de série, {len(selected)} épisodes" if len(selected) > 1 else "film"
    lines = [f"Titres du DVD ({kind}) :"]
    for title in scan.titles:
        marks = [mark for mark, present in (("principal", title.index == scan.main_feature),
                                             ("à ripper", title in selected)) if present]
        lines.append(f"  n° {title.index} — {_duration(title.duration_seconds)}" + (f" [{', '.join(marks)}]" if marks else ""))
    for title in selected:
        lines.extend(describe_tracks(title))
    return lines


def describe_tracks(title: Title) -> list[str]:
    lines = [f"Titre n° {title.index} — pistes audio ({len(title.audio)}) :"]
    lines.extend(_audio_line(track) for track in title.audio)
    lines.append(f"Titre n° {title.index} — sous-titres ({len(title.subtitles)}) :")
    lines.extend(_subtitle_line(track) for track in title.subtitles)
    return lines


def _duration(seconds: int) -> str:
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes:02d} min {seconds:02d} s"


def _audio_line(track: AudioTrack) -> str:
    flags = _flags(commentaire=track.commentary, audiodescription=track.audio_description)
    return f"  {track.number}. {track.language} — {track.description}{flags}"


def _subtitle_line(track: SubtitleTrack) -> str:
    flags = _flags(malentendants=track.hearing_impaired, forcés=track.forced, commentaire=track.commentary)
    return f"  {track.number}. {track.language} — {track.description}{flags}"


def _flags(**flags: bool) -> str:
    names = [name for name, value in flags.items() if value]
    return f" [{', '.join(names)}]" if names else ""
