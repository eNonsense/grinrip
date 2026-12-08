"""Building of the HandBrakeCLI command for a title and the chosen tracks.

The preset ("Fast 1080p30" by default) sets the video: fast H.264, 1080p maximum without
upscaling, source frame rate capped at 30 fps. The options that follow the preset
correct it where it departs from the brief: MKV container (not MP4), subtitles
never burned in (the preset burns in the forced ones), tracks chosen explicitly.
The forced subtitles were searched for before encoding (forced_search.py).
"""

from pathlib import Path

from grinrip.i18n import _
from grinrip.tracks.langcodes import language_name
from grinrip.tracks.selection import TrackSelection
from grinrip.tracks.subtitles import SubtitleOutput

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
        *_subtitle_options(selection),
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


def _subtitle_options(selection: TrackSelection) -> list[str]:
    """Subtitles in separate tracks, never burned in; only the forced track of the original language is default.

    The indices of --subtitle-forced and --subtitle-default are positions in the
    --subtitle list (starting at 1), not DVD track numbers.
    """
    outputs = selection.subtitles
    if not outputs:
        return ["--subtitle", "none"]
    positions = list(enumerate(outputs, start=1))
    forced = [str(position) for position, output in positions if output.forced_only]  # HandBrake filter
    default = next((str(position) for position, output in positions if output.default), "none")
    options = [
        "--subtitle", ",".join(str(output.source.number) for output in outputs),
        "--subname", ",".join(subtitle_name(output) for output in outputs),
        "--subtitle-burned=none",
        f"--subtitle-default={default}",
    ]
    if forced:
        options.append("--subtitle-forced=" + ",".join(forced))
    return options


def subtitle_name(output: SubtitleOutput) -> str:
    """Name of the track in media players, in the user's language: "French", "English (SDH)", "Korean (forced)"."""
    name = language_name(output.source.language)
    if output.forced:
        return _("{language} (forced)").format(language=name)
    if output.source.hearing_impaired:
        return _("{language} (SDH)").format(language=name)
    return name
