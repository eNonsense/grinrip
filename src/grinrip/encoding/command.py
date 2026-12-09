"""Building of the HandBrakeCLI command for a title and the chosen tracks.

The preset ("Fast 1080p30" by default) sets the video: fast H.264, 1080p maximum without
upscaling, source frame rate capped at 30 fps. The options that follow the preset
correct it where it departs from the brief: MKV container (not MP4), audio tracks
chosen explicitly, and no subtitles: grinrip reads them from the DVD and adds them
afterwards (dvd_subtitles.py, mux.py), because the distribution builds of HandBrake
place them at wrong times.
"""

from pathlib import Path

from grinrip.tracks.langcodes import language_name
from grinrip.tracks.selection import TrackSelection

AUDIO_ENCODER = "av_aac"
AUDIO_MIXDOWN = "stereo"  # the 5.1 tracks kept are converted to stereo
AUDIO_BITRATE = "160"


def build_command(
    mount_point: Path,
    title: int,
    selection: TrackSelection,
    preset_options: list[str],
    encoder_preset: str,
    output: Path,
    stop_after_seconds: int | None = None,
) -> list[str]:
    command = [
        "HandBrakeCLI",
        "--input", str(mount_point),
        "--title", str(title),
        *preset_options,  # preset of the configuration, without its search for forced subtitles (preset.py)
        "--encoder-preset", encoder_preset,  # x264 speed, a setting
        "--format", "av_mkv",
        "--output", str(output),
        *_audio_options(selection),
        "--subtitle", "none",
    ]
    if stop_after_seconds:
        command += ["--stop-at", f"seconds:{stop_after_seconds}"]
    return command


def _audio_options(selection: TrackSelection) -> list[str]:
    """Tracks in the chosen order; HandBrake marks the first one as the default track."""
    if not selection.audio:
        return ["--audio", "none"]
    count = len(selection.audio)
    return [
        "--audio", ",".join(str(track.number) for track in selection.audio),
        "--aname", ",".join(language_name(track.language) for track in selection.audio),
        "--aencoder", ",".join([AUDIO_ENCODER] * count),
        "--mixdown", ",".join([AUDIO_MIXDOWN] * count),
        "--ab", ",".join([AUDIO_BITRATE] * count),
    ]
