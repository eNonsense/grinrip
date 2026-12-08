"""Reading and creation of the configuration file ~/.grinrip_config (INI format)."""

import configparser
from dataclasses import dataclass
from pathlib import Path

from grinrip.config import values
from grinrip.config.template import default_config_text
from grinrip.i18n import _

TRANSFER_METHODS = ("rsync", "scp", "sftp")
ENCODER_PRESETS = ("ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow")


class ConfigError(Exception):
    """Invalid configuration file; the message is meant for the user."""


@dataclass(frozen=True)
class TransferSettings:
    enabled: bool
    method: str
    host: str
    remote_path: str
    port: int | None = None  # None: port from ~/.ssh/config, or 22


@dataclass(frozen=True)
class Config:
    destination: Path
    dialog_timeout: int
    episode_min_minutes: int
    open_destination: bool
    preset: str
    encoder_preset: str
    dub_language: str
    fallback_language: str
    subtitle_languages: tuple[str, ...]
    subtitle_hearing_impaired: bool
    subtitle_forced: bool
    tmdb_api_key: str
    transfer: TransferSettings


def default_config_path() -> Path:
    return Path.home() / ".grinrip_config"


def ensure_config_file(path: Path) -> bool:
    """Creates the file with the default values if it does not exist.

    Never modifies an existing file. Returns True if the file was created.
    """
    try:
        with path.open("x", encoding="utf-8") as file:
            file.write(default_config_text())
    except FileExistsError:
        return False
    return True


def load_config(path: Path) -> Config:
    """Reads the configuration; missing settings take their default value."""
    return parse_config(path.read_text(encoding="utf-8") if path.exists() else "", path)


def parse_config(text: str, path: Path) -> Config:
    """Reads the configuration from the text of the file `path` (quoted in error messages)."""
    parser = _new_parser()
    parser.read_string(default_config_text())
    user = _new_parser()
    try:
        user.read_string(text, source=str(path))
    except configparser.Error as error:
        raise ConfigError(_("{path}: unreadable file ({error}).").format(path=path, error=error)) from error
    _reject_unknown_settings(user, parser, path)
    parser.read_dict(user)
    try:
        return _build_config(parser)
    except ValueError as error:
        raise ConfigError(_("{path}: {error}").format(path=path, error=error)) from error


def _new_parser() -> configparser.ConfigParser:
    return configparser.ConfigParser(interpolation=None)


def _reject_unknown_settings(
    user: configparser.ConfigParser, defaults: configparser.ConfigParser, path: Path
) -> None:
    """Reports unknown sections and settings, often caused by a typo."""
    for section in user.sections():
        if not defaults.has_section(section):
            raise ConfigError(_("{path}: unknown section [{section}].").format(path=path, section=section))
        for key in user[section]:
            if not defaults.has_option(section, key):
                raise ConfigError(_("{path}: unknown setting \"{key}\" in [{section}].").format(
                    path=path, key=key, section=section))


def _build_config(parser: configparser.ConfigParser) -> Config:
    return Config(
        destination=Path(parser.get("general", "destination")).expanduser(),
        dialog_timeout=values.get_positive_int(parser, "general", "dialog_timeout"),
        episode_min_minutes=values.get_positive_int(parser, "general", "episode_min_minutes"),
        open_destination=values.get_bool(parser, "general", "open_destination"),
        preset=parser.get("encoding", "preset"),
        encoder_preset=values.get_choice(parser, "encoding", "encoder_preset", ENCODER_PRESETS),
        dub_language=values.get_language(parser, "audio", "dub_language"),
        fallback_language=values.get_language(parser, "audio", "fallback_language"),
        subtitle_languages=values.get_languages(parser, "subtitles", "languages"),
        subtitle_hearing_impaired=values.get_bool(parser, "subtitles", "hearing_impaired"),
        subtitle_forced=values.get_bool(parser, "subtitles", "forced"),
        tmdb_api_key=parser.get("tmdb", "api_key"),
        transfer=_build_transfer(parser),
    )


def _build_transfer(parser: configparser.ConfigParser) -> TransferSettings:
    transfer = TransferSettings(
        enabled=values.get_bool(parser, "transfer", "enabled"),
        method=parser.get("transfer", "method").lower(),
        host=parser.get("transfer", "host"),
        remote_path=parser.get("transfer", "remote_path"),
        port=values.get_port(parser, "transfer", "port"),
    )
    if transfer.method not in TRANSFER_METHODS:
        raise ValueError(_("[transfer] method must be {methods} or {last}.").format(
            methods=", ".join(TRANSFER_METHODS[:-1]), last=TRANSFER_METHODS[-1]))
    if transfer.enabled and not (transfer.host and transfer.remote_path):
        raise ValueError(_("[transfer] host and remote_path are required if enabled = yes."))
    return transfer
