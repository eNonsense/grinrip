"""Adding the subtitle tracks to the film encoded by HandBrake, with mkvmerge (Muxer interface of services.py).

HandBrake encodes the video and the audio; the subtitles, read from the DVD
(dvd_subtitles.py), are VobSub files (.idx and .sub). mkvmerge writes the
final film from both, without re-encoding anything.
"""

import subprocess
from dataclasses import dataclass
from pathlib import Path

from grinrip.encoding.encode import EncodeError
from grinrip.i18n import _

WARNINGS = 1  # exit code of mkvmerge: done, with warnings


@dataclass(frozen=True)
class SubtitleFile:
    idx: Path  # the .sub file sits next to it
    name: str  # shown by media players: "French (forced)"
    language: str  # ISO 639-1 code: "fr"
    default: bool  # shown automatically
    forced: bool  # holds forced subtitles


def mux_command(video: Path, subtitles: list[SubtitleFile], output: Path) -> list[str]:
    """mkvmerge command: the film as it is, then each subtitle track with its name, language and flags."""
    command = ["mkvmerge", "--output", str(output), "--no-subtitles", str(video)]
    for subtitle in subtitles:
        command += [
            "--language", f"0:{subtitle.language}",
            "--track-name", f"0:{subtitle.name}",
            "--default-track-flag", f"0:{_yes_no(subtitle.default)}",
            "--forced-display-flag", f"0:{_yes_no(subtitle.forced)}",
            str(subtitle.idx),
        ]
    return command


def _yes_no(value: bool) -> str:
    return "yes" if value else "no"


class MkvMerge:
    def mux(self, command: list[str], log_path: Path) -> None:
        """Run mkvmerge; its output goes to the log. Raise EncodeError on failure."""
        with log_path.open("ab") as log:
            try:
                code = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=False).returncode
            except FileNotFoundError as error:
                raise EncodeError(_("mkvmerge is missing (package mkvtoolnix).")) from error
        if code not in (0, WARNINGS):
            raise EncodeError(_("mkvmerge failed (code {code}).").format(code=code))
