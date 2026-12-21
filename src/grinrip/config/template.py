"""Default content of ~/.grinrip_config.

This text is the only source of the default values: it is written as is
when the file is created, and read before the user's file. Its comments are
translated into the user's language; the default films folder is in the user's
videos folder (XDG_VIDEOS_DIR: ~/Vidéos in French, ~/Videos in English).
"""

import re
from dataclasses import dataclass
from pathlib import Path

from grinrip.i18n import N_, _

USER_DIRS = Path(".config") / "user-dirs.dirs"  # relative to the home folder


@dataclass(frozen=True)
class Setting:
    comment: str  # English, marked with N_(); one line per comment line
    key: str
    value: str = ""


HEADER = N_("grinrip configuration.\n"
            "Lines starting with # are comments.\n"
            "A deleted setting takes back its default value.\n"
            "Languages: two-letter codes (fr, en, es, ko…).")

SECTIONS: list[tuple[str, list[Setting]]] = [
    ("general", [
        Setting(N_("Folder where the ripped films are saved."), "destination"),
        Setting(N_("Delay (in seconds) of the \"Rip this DVD?\" question, with a countdown shown.\n"
                   "Without an answer within this delay, the rip starts."), "dialog_timeout", "30"),
        Setting(N_("Series DVD: from two titles of this length (in minutes),\n"
                   "each one is ripped as an episode. Otherwise, only the main film is ripped."),
                "episode_min_minutes", "20"),
        Setting(N_("Open the films folder in the file manager at the end of the rip\n"
                   "(yes / no): the network disk folder if the copy is enabled and succeeded."),
                "open_destination", "yes"),
    ]),
    ("encoding", [
        Setting(N_("HandBrake preset used for encoding."), "preset", "Fast 1080p30"),
        Setting(N_("Speed of the x264 encoder: ultrafast, superfast, veryfast, faster, fast,\n"
                   "medium, slow… The faster, the bigger the file for the same quality."), "encoder_preset", "fast"),
    ]),
    ("audio", [
        Setting(N_("The track in the original language is always kept, first.\n"
                   "Dubbing language added second (none if it is already the original language)."),
                "dub_language", "fr"),
        Setting(N_("Language added second if the DVD has no track in the dubbing language."),
                "fallback_language", "en"),
    ]),
    ("subtitles", [
        Setting(N_("Subtitle languages kept, in order, separated by commas."), "languages", "fr, en"),
        Setting(N_("Also keep the subtitles for the deaf and hard of hearing in these languages."),
                "hearing_impaired", "yes"),
        Setting(N_("Forced subtitles: translation shown automatically when a character speaks a\n"
                   "language other than that of the audio track. A \"forced\" track is added for\n"
                   "each audio language; the one of the original language is shown automatically."),
                "forced", "yes"),
    ]),
    ("tmdb", [
        Setting(N_("Personal TMDb API key (https://www.themoviedb.org/settings/api), used to find\n"
                   "the name, year and original language of the film. Empty: grinrip's own key is used;\n"
                   "a personal key is only needed if TMDb ever refuses it."),
                "api_key"),
    ]),
    ("transfer", [
        Setting(N_("Copy the film to a network disk after encoding (yes / no)."), "enabled", "no"),
        Setting(N_("Command used: rsync, scp or sftp. Authentication is done with an SSH key.\n"
                   "sftp suits accounts limited to SFTP, where rsync is refused."), "method", "rsync"),
        Setting(N_("Server, as user@server, or a host name declared in ~/.ssh/config."), "host"),
        Setting(N_("SSH port of the server. Empty: the port in ~/.ssh/config, otherwise 22."), "port"),
        Setting(N_("Destination folder on the server."), "remote_path"),
    ]),
]


def videos_folder(home: Path | None = None) -> str:
    """The user's videos folder, written with ~ when it is in the home folder."""
    home = home or Path.home()
    try:
        text = (home / USER_DIRS).read_text(encoding="utf-8")
    except OSError:
        text = ""
    match = re.search(r'^XDG_VIDEOS_DIR="(.*)"', text, re.MULTILINE)
    folder = match[1].replace("$HOME", "~", 1) if match else "~/Videos"
    folder = folder.rstrip("/")
    return folder if folder not in ("", "~") else "~/Videos"


def default_config_text(home: Path | None = None) -> str:
    """The default configuration file, with its comments in the user's language."""
    values = {"destination": f"{videos_folder(home)}/grinrip"}
    lines = [*_comment(HEADER)]
    for section, settings in SECTIONS:
        lines += ["", f"[{section}]"]
        for setting in settings:
            value = values.get(setting.key, setting.value)
            lines += [*_comment(setting.comment), f"{setting.key} = {value}" if value else f"{setting.key} ="]
    return "\n".join(lines) + "\n"


def _comment(message: str) -> list[str]:
    return [f"# {line}" for line in _(message).splitlines()]
