"""Construction de la commande HandBrakeCLI pour un titre et des pistes choisies.

Le preset (« Fast 1080p30 » par défaut) fixe la vidéo : H.264 rapide, 1080p maximum sans
agrandissement, cadence de la source plafonnée à 30 i/s. Les options qui suivent
le preset le corrigent là où il s'écarte du brief : conteneur MKV (et non MP4),
sous-titres jamais incrustés (le preset incruste les forcés), pistes choisies explicitement.
Les sous-titres forcés ont été cherchés avant l'encodage (forced_search.py).
"""

from pathlib import Path

from grinrip.tracks.langcodes import language_name
from grinrip.tracks.selection import TrackSelection
from grinrip.tracks.subtitles import SubtitleOutput

AUDIO_ENCODER = "av_aac"
AUDIO_MIXDOWN = "stereo"  # les pistes 5.1 gardées sont converties en stéréo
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
        *preset_options,  # preset de la configuration, sans sa recherche des sous-titres forcés (preset.py)
        "--encoder-preset", encoder_preset,  # vitesse de x264, réglable
        "--format", "av_mkv",
        "--output", str(output),
        *_audio_options(selection),
        *_subtitle_options(selection),
    ]
    if stop_after_seconds:
        command += ["--stop-at", f"seconds:{stop_after_seconds}"]
    return command


def _audio_options(selection: TrackSelection) -> list[str]:
    """Pistes dans l'ordre choisi ; HandBrake marque la première comme piste par défaut."""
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
    """Sous-titres en pistes séparées, jamais incrustés ; seule la piste forcée de la VO est par défaut.

    Les indices de --subtitle-forced et --subtitle-default désignent des positions
    dans la liste --subtitle (à partir de 1), et non des numéros de piste du DVD.
    """
    outputs = selection.subtitles
    if not outputs:
        return ["--subtitle", "none"]
    positions = list(enumerate(outputs, start=1))
    forced = [str(position) for position, output in positions if output.forced_only]  # filtre de HandBrake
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
    """Nom de la piste dans les lecteurs : « Français », « Anglais (malentendants) », « Coréen (forcés) »."""
    name = language_name(output.source.language)
    if output.forced:
        return f"{name} (forcés)"
    if output.source.hearing_impaired:
        return f"{name} (malentendants)"
    return name
