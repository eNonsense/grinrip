"""scan command: print the titles of the DVD, those that would be ripped, and their tracks."""

from collections.abc import Callable
from pathlib import Path

from grinrip.config.settings import ConfigError, load_config
from grinrip.disc.scan import AudioTrack, ScanError, ScanResult, SubtitleTrack, Title, scan_disc
from grinrip.disc.titles import select_titles
from grinrip.i18n import N_, _, ngettext

MAIN = N_("main")
TO_RIP = N_("to rip")
COMMENTARY = N_("commentary")
AUDIO_DESCRIPTION = N_("audio description")
HEARING_IMPAIRED = N_("SDH")
FORCED = N_("forced")


def run_scan(mount_point: Path, config_path: Path, out: Callable[[str], None] = print) -> int:
    try:
        config = load_config(config_path)
        scan = scan_disc(mount_point)
    except (ConfigError, ScanError) as error:
        out(_("Scan failed: {error}").format(error=error))
        return 1
    for line in describe(scan, select_titles(scan, config.episode_min_minutes)):
        out(line)
    return 0


def describe(scan: ScanResult, selected: list[Title]) -> list[str]:
    if len(selected) > 1:
        header = ngettext("DVD titles (series DVD, {count} episode):", "DVD titles (series DVD, {count} episodes):",
                          len(selected)).format(count=len(selected))
    else:
        header = _("DVD titles (film):")
    lines = [header]
    for title in scan.titles:
        duration = _duration(title.duration_seconds)
        line = "  " + _("No. {number} — {duration}").format(number=title.index, duration=duration)
        lines.append(line + _marks(((MAIN, title.index == scan.main_feature), (TO_RIP, title in selected))))
    for title in selected:
        lines.extend(describe_tracks(title))
    return lines


def describe_tracks(title: Title) -> list[str]:
    lines = [_("Title {number} — audio tracks ({count}):").format(number=title.index, count=len(title.audio))]
    lines.extend(_audio_line(track) for track in title.audio)
    lines.append(_("Title {number} — subtitles ({count}):").format(number=title.index, count=len(title.subtitles)))
    lines.extend(_subtitle_line(track) for track in title.subtitles)
    return lines


def _duration(seconds: int) -> str:
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return _("{hours} h {minutes} min {seconds} s").format(hours=hours, minutes=f"{minutes:02d}", seconds=f"{seconds:02d}")


def _audio_line(track: AudioTrack) -> str:
    flags = _marks(((COMMENTARY, track.commentary), (AUDIO_DESCRIPTION, track.audio_description)))
    return f"  {track.number}. {track.language} — {track.description}{flags}"


def _subtitle_line(track: SubtitleTrack) -> str:
    flags = _marks(((HEARING_IMPAIRED, track.hearing_impaired), (FORCED, track.forced),
                    (COMMENTARY, track.commentary)))
    return f"  {track.number}. {track.language} — {track.description}{flags}"


def _marks(marks: tuple[tuple[str, bool], ...]) -> str:
    """The translated names of the marks present, in brackets; empty if there is none."""
    names = [_(name) for name, present in marks if present]
    return f" [{', '.join(names)}]" if names else ""
