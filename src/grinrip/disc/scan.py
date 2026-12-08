"""Analyse du DVD avec HandBrakeCLI : titre principal, pistes audio et sous-titres."""

import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from grinrip.tracks.langcodes import to_two_letter

# Exécute une commande et renvoie (code de sortie, sortie standard).
Runner = Callable[[list[str]], tuple[int, str]]

TITLE_SET_MARKER = "JSON Title Set:"


class ScanError(Exception):
    """Analyse impossible ; le message est destiné à l'utilisateur."""


@dataclass(frozen=True)
class AudioTrack:
    number: int  # numéro de piste pour HandBrakeCLI (à partir de 1)
    language: str  # code à deux lettres, ou « und »
    channels: int  # canaux, caisson de basses compris (6 pour du 5.1)
    commentary: bool
    audio_description: bool  # piste pour malvoyants
    description: str

    @property
    def is_surround(self) -> bool:
        return self.channels > 2


@dataclass(frozen=True)
class SubtitleTrack:
    number: int
    language: str
    hearing_impaired: bool  # sous-titres pour sourds et malentendants
    forced: bool
    commentary: bool
    description: str


@dataclass(frozen=True)
class Title:
    index: int  # numéro du titre sur le DVD
    duration_seconds: int
    audio: tuple[AudioTrack, ...]
    subtitles: tuple[SubtitleTrack, ...]


@dataclass(frozen=True)
class ScanResult:
    titles: tuple[Title, ...]  # dans l'ordre du DVD
    main_feature: int | None  # n° du film principal selon HandBrake

    def main_title(self) -> Title:
        """Film principal désigné par HandBrake ; à défaut, le titre le plus long."""
        for title in self.titles:
            if title.index == self.main_feature:
                return title
        return max(self.titles, key=lambda title: title.duration_seconds)


def run_command(args: list[str]) -> tuple[int, str]:
    result = subprocess.run(args, capture_output=True, text=True, check=False)
    return result.returncode, result.stdout


def scan_disc(mount_point: Path, run: Runner = run_command) -> ScanResult:
    """Analyse le DVD et renvoie tous ses titres."""
    code, output = run(["HandBrakeCLI", "--input", str(mount_point), "--scan", "--main-feature", "--json"])
    if code != 0:
        raise ScanError(f"HandBrakeCLI n'a pas pu analyser le DVD (code {code}).")
    return parse_scan_output(output)


def parse_scan_output(output: str) -> ScanResult:
    """Extrait les titres de la sortie de HandBrakeCLI --scan --json.

    La sortie mêle plusieurs blocs JSON (version, progression…) ; seul le bloc
    « JSON Title Set » décrit les titres.
    """
    start = output.find(TITLE_SET_MARKER)
    if start < 0:
        raise ScanError("Aucun titre vidéo trouvé sur le DVD.")
    text = output[start + len(TITLE_SET_MARKER):].lstrip()
    try:
        title_set, _ = json.JSONDecoder().raw_decode(text)
    except json.JSONDecodeError as error:
        raise ScanError(f"Résultat d'analyse illisible ({error}).") from error
    titles = tuple(_parse_title(title) for title in title_set.get("TitleList") or [])
    if not titles:
        raise ScanError("Aucun titre vidéo trouvé sur le DVD.")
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
