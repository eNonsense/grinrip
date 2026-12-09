"""DVD scan with HandBrakeCLI: main title, audio tracks and subtitles."""

import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from grinrip.disc.scan_runner import ScanRunner, never, run_until_cancelled
from grinrip.i18n import _
from grinrip.tracks.langcodes import to_two_letter

# Runs a command and returns (exit code, standard output).
Runner = Callable[[list[str]], tuple[int, str]]

TITLE_SET_MARKER = "JSON Title Set:"


class ScanError(Exception):
    """Scan impossible; the message is meant for the user."""


@dataclass(frozen=True)
class AudioTrack:
    number: int  # track number for HandBrakeCLI (starting at 1)
    language: str  # two-letter code, or "und"
    channels: int  # channels, subwoofer included (6 for 5.1)
    commentary: bool
    audio_description: bool  # track for the visually impaired
    description: str

    @property
    def is_surround(self) -> bool:
        return self.channels > 2


@dataclass(frozen=True)
class SubtitleTrack:
    number: int
    language: str
    hearing_impaired: bool  # subtitles for the deaf and hard of hearing (SDH)
    forced: bool
    commentary: bool
    description: str


@dataclass(frozen=True)
class Title:
    index: int  # title number on the DVD
    duration_seconds: int
    audio: tuple[AudioTrack, ...]
    subtitles: tuple[SubtitleTrack, ...]


@dataclass(frozen=True)
class ScanResult:
    titles: tuple[Title, ...]  # in DVD order
    main_feature: int | None  # number of the main film according to HandBrake

    def main_title(self) -> Title:
        """Main film designated by HandBrake; otherwise, the longest title."""
        for title in self.titles:
            if title.index == self.main_feature:
                return title
        return max(self.titles, key=lambda title: title.duration_seconds)


def run_command(args: list[str]) -> tuple[int, str]:
    result = subprocess.run(args, capture_output=True, text=True, check=False)
    return result.returncode, result.stdout


def scan_disc(mount_point: Path, cancelled: Callable[[], bool] = never,
              run: ScanRunner = run_until_cancelled) -> ScanResult:
    """Scan the DVD and return all its titles; ScanCancelled if `cancelled()` becomes true meanwhile."""
    code, output = run(["HandBrakeCLI", "--input", str(mount_point), "--scan", "--main-feature", "--json"],
                       cancelled)
    if code != 0:
        raise ScanError(_("HandBrakeCLI could not scan the DVD (code {code}).").format(code=code))
    return parse_scan_output(output)


def parse_scan_output(output: str) -> ScanResult:
    """Extract the titles from the output of HandBrakeCLI --scan --json.

    The output mixes several JSON blocks (version, progress…); only the
    "JSON Title Set" block describes the titles.
    """
    start = output.find(TITLE_SET_MARKER)
    if start < 0:
        raise ScanError(_("No video title found on the DVD."))
    text = output[start + len(TITLE_SET_MARKER):].lstrip()
    try:
        title_set, _end = json.JSONDecoder().raw_decode(text)
    except json.JSONDecodeError as error:
        raise ScanError(_("Unreadable scan result ({error}).").format(error=error)) from error
    titles = tuple(_parse_title(title) for title in title_set.get("TitleList") or [])
    if not titles:
        raise ScanError(_("No video title found on the DVD."))
    return ScanResult(titles=titles, main_feature=title_set.get("MainFeature"))


def _duration_seconds(title: dict[str, Any]) -> int:
    duration = title.get("Duration", {})
    return duration.get("Hours", 0) * 3600 + duration.get("Minutes", 0) * 60 + duration.get("Seconds", 0)


def _parse_title(title: dict[str, Any]) -> Title:
    return Title(
        index=title["Index"],
        duration_seconds=_duration_seconds(title),
        audio=tuple(_parse_audio(track) for track in title.get("AudioList", [])),
        subtitles=tuple(_parse_subtitle(track) for track in title.get("SubtitleList", [])),
    )


def _parse_audio(track: dict[str, Any]) -> AudioTrack:
    attributes = track.get("Attributes", {})
    return AudioTrack(
        number=track["TrackNumber"],
        language=to_two_letter(track.get("LanguageCode", "")),
        channels=track.get("ChannelCount", 2),
        commentary=attributes.get("Commentary", False) or attributes.get("AltCommentary", False),
        audio_description=attributes.get("VisuallyImpaired", False),
        description=track.get("Description", ""),
    )


def _parse_subtitle(track: dict[str, Any]) -> SubtitleTrack:
    attributes = track.get("Attributes", {})
    return SubtitleTrack(
        number=track["TrackNumber"],
        language=to_two_letter(track.get("LanguageCode", "")),
        hearing_impaired=attributes.get("ClosedCaption", False),
        forced=attributes.get("Forced", False),
        commentary=attributes.get("Commentary", False),
        description=track.get("Language", ""),
    )
