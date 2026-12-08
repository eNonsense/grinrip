"""Search for the forced subtitles of a language by HandBrake, before encoding.

HandBrake can find forced subtitles ("Foreign Audio Search"): it reads all the
subtitle tracks in the language of the first audio track and picks either
images flagged as forced, or a dedicated track, used 10 % of the time or less.
It only does so for one language at a time: grinrip therefore runs it once per
audio language kept, putting that language as the first audio track, and stops
it as soon as the search is over, before any encoding.

The result is read in HandBrake's log (undocumented format, HandBrake 1.7):
  Subtitle track 14 (id 0x2ebd) 'English (Wide Screen) [VOBSUB]': 1 hits (0 forced)
  Found a subtitle candidate with id 0x2ebd
The "track" number starts at 0: this is DVD track 15.
"""

import re
from collections.abc import Callable
from pathlib import Path

from grinrip.encoding.encode import EncodeCancelled, EncodeError, Starter, raw_progress, start_handbrake
from grinrip.i18n import _
from grinrip.tracks.subtitles import ForcedTrack

CANDIDATE_PATTERN = re.compile(r"Found a subtitle candidate with id (0x[0-9a-fA-F]+)")
HITS_PATTERN = re.compile(r"Subtitle track (\d+) \(id (0x[0-9a-fA-F]+)\) '.*': (\d+) hits \((\d+) forced\)")

# Receives the progress of the search (0 to 100); returns False to cancel.
SearchProgress = Callable[[float], bool]


def search_command(mount_point: Path, title: int, audio_track: int, preset_options: list[str],
                   output: Path, stop_after_seconds: int | None = None) -> list[str]:
    """Command that searches for forced subtitles in the language of the audio track `audio_track`."""
    command = [
        "HandBrakeCLI", "--input", str(mount_point), "--title", str(title), *preset_options,
        "--format", "av_mkv", "--output", str(output), "--audio", str(audio_track),
        "--subtitle", "scan", "--subtitle-forced=1", "--subtitle-burned=none",
    ]
    if stop_after_seconds:
        command += ["--stop-at", f"seconds:{stop_after_seconds}"]
    return command


def parse_search_log(text: str) -> ForcedTrack | None:
    """Track picked by HandBrake, read in its log; None if it picked none."""
    candidates = CANDIDATE_PATTERN.findall(text)
    if not candidates:
        return None
    for track, track_id, _hits, forced in HITS_PATTERN.findall(text):
        if track_id.lower() == candidates[-1].lower():
            return ForcedTrack(number=int(track) + 1, flagged_only=int(forced) > 0)
    return None


def search_forced(command: list[str], output: Path, log_path: Path, on_progress: SearchProgress,
                  start: Starter = start_handbrake) -> ForcedTrack | None:
    """Run the search and stop HandBrake as soon as it moves on to encoding; the started file is deleted.

    The search is task 1 of 2; if HandBrake announces a single task, it had no
    track to examine in this language and starts encoding straight away.
    """
    offset = log_path.stat().st_size if log_path.exists() else 0
    stopped = False
    with log_path.open("ab") as log:
        process = start(command, log)
        try:
            assert process.stdout is not None
            for task, count, percent in raw_progress(process.stdout):
                if count == 1 or task > 1:
                    stopped = True
                    break
                if not on_progress(percent):
                    stopped = True
                    raise EncodeCancelled()
        finally:
            if stopped and process.poll() is None:
                process.terminate()
            code = process.wait()
            output.unlink(missing_ok=True)
    if not stopped and code != 0:
        raise EncodeError(
            _("HandBrakeCLI failed while searching for forced subtitles (code {code}).").format(code=code))
    return parse_search_log(_read_from(log_path, offset))


def _read_from(path: Path, offset: int) -> str:
    with path.open("rb") as log:
        log.seek(offset)
        return log.read().decode("utf-8", errors="replace")
