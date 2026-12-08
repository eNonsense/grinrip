"""In-place modification of ~/.grinrip_config, for the configuration editor.

Only the lines of the changed settings change: comments, order, blank lines
and settings added by hand stay identical. The new text is validated before
anything is written, the old file is backed up, and writing goes through a
renamed temporary file: never a half-written file.
"""

import os
import re
import tempfile
from pathlib import Path

from grinrip.config.settings import Config, parse_config
from grinrip.config.template import default_config_text

# Settings to change: (section, key) → value, as written in the file.
Changes = dict[tuple[str, str], str]

SECTION_LINE = re.compile(r"^\s*\[(?P<name>[^\]]+)\]\s*$")
SETTING_LINE = re.compile(r"^(?P<key>[^#;\s\[][^=:]*?)(?P<separator>\s*[=:])\s*(?P<value>.*?)\s*$")


def backup_path(path: Path) -> Path:
    return path.with_name(path.name + ".bak")


def update_config_text(text: str, changes: Changes) -> str:
    """New text of the file, with the values of `changes`.

    A missing setting is added at the end of its section; a missing section,
    at the end of the file.
    """
    lines = text.splitlines(keepends=True)
    pending = {(section.lower(), key.lower()): (key, value) for (section, key), value in changes.items()}
    section_ends: dict[str, int] = {}  # section → index of its last setting line (or of its header)
    section = ""
    for index, line in enumerate(lines):
        header = SECTION_LINE.match(line)
        if header:
            section = header["name"].strip().lower()
            section_ends[section] = index
            continue
        setting = SETTING_LINE.match(line)
        if setting and section:
            section_ends[section] = index
            change = pending.pop((section, setting["key"].strip().lower()), None)
            if change is not None and change[1] != setting["value"]:
                lines[index] = _setting_line(setting["key"], change[1], setting["separator"], _ending(line))
    return "".join(_add_missing(lines, section_ends, pending))


def save_config(path: Path, changes: Changes) -> Config:
    """Saves `changes` into `path` and returns the resulting configuration.

    Raises ConfigError, without writing anything, if the result is not valid. A
    missing file is created from the default template, comments included.
    """
    old_text = path.read_text(encoding="utf-8") if path.exists() else default_config_text()
    new_text = update_config_text(old_text, changes)
    config = parse_config(new_text, path)
    if path.exists() and new_text == old_text:
        return config
    if path.exists():
        _write_atomically(backup_path(path), old_text, path.stat().st_mode)
    _write_atomically(path, new_text, path.stat().st_mode if path.exists() else 0o644)
    return config


def _setting_line(key: str, value: str, separator: str = " =", ending: str = "\n") -> str:
    return f"{key}{separator}{' ' if value else ''}{value}{ending}"


def _ending(line: str) -> str:
    return line[len(line.rstrip("\r\n")):] or "\n"


def _add_missing(lines: list[str], section_ends: dict[str, int], pending: dict) -> list[str]:
    """Adds the remaining settings: at the end of their section, otherwise in a new section."""
    insertions: dict[int, list[str]] = {}
    new_sections: dict[str, list[str]] = {}
    for (section, _), (key, value) in pending.items():
        added = [*template_comment(section, key), _setting_line(key, value)]
        if section in section_ends:
            insertions.setdefault(section_ends[section], []).extend(added)
        else:
            new_sections.setdefault(section, []).extend(added)
    result: list[str] = []
    for index, line in enumerate(lines):
        result.append(line)
        if index in insertions:
            if not line.endswith("\n"):
                result[-1] = line + "\n"
            result.extend(insertions[index])
    if new_sections and result and not result[-1].endswith("\n"):
        result[-1] += "\n"
    for section, settings in new_sections.items():
        result.extend(["\n" if result else "", f"[{section}]\n", *settings])
    return result


def template_comment(section: str, key: str) -> list[str]:
    """Comment lines that precede this setting in the default template."""
    comments: list[str] = []
    current = ""
    for line in default_config_text().splitlines(keepends=True):
        header = SECTION_LINE.match(line)
        setting = SETTING_LINE.match(line)
        if header:
            current, comments = header["name"].strip().lower(), []
        elif line.lstrip().startswith("#"):
            comments.append(line)
        elif setting and current == section.lower() and setting["key"].strip().lower() == key.lower():
            return comments
        else:
            comments = []
    return []


def _write_atomically(path: Path, text: str, mode: int) -> None:
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        os.chmod(temporary, mode & 0o777)
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
