"""Reading of a gettext .po file and its compilation to the binary .mo format.

Used to load the translations directly from the sources, without msgfmt; the
Debian package compiles them with msgfmt. Fuzzy and untranslated entries are
left out, as msgfmt does.
"""

import ast
import struct
from dataclasses import dataclass, field

MO_MAGIC = 0x950412DE


@dataclass
class PoEntry:
    msgid: str = ""
    msgid_plural: str | None = None
    msgstr: dict[int, str] = field(default_factory=dict)  # index → text (0 when there is no plural)
    fuzzy: bool = False

    @property
    def translated(self) -> bool:
        return not self.fuzzy and bool(self.msgstr) and all(self.msgstr.values())


def parse_po(text: str) -> list[PoEntry]:
    """Entries of a .po file, header included (its msgid is empty)."""
    entries: list[PoEntry] = []
    entry = PoEntry()
    target: tuple[str, int] | None = None  # field that continued strings belong to
    for raw in text.splitlines() + [""]:
        line = raw.strip()
        if not line:
            if target is not None:
                entries.append(entry)
            entry, target = PoEntry(), None
        elif line.startswith("#,"):
            entry.fuzzy = entry.fuzzy or "fuzzy" in line
        elif line.startswith("#"):
            continue
        elif line.startswith('"'):
            _append(entry, target, ast.literal_eval(line))
        else:
            keyword, _, value = line.partition(" ")
            target = _target(keyword)
            _append(entry, target, ast.literal_eval(value))
    return entries


def _target(keyword: str) -> tuple[str, int]:
    if keyword.startswith("msgstr["):
        return "msgstr", int(keyword[7:-1])
    if keyword in ("msgid", "msgid_plural", "msgstr"):
        return keyword, 0
    raise ValueError(f"unknown .po keyword: {keyword}")


def _append(entry: PoEntry, target: tuple[str, int] | None, text: str) -> None:
    if target is None:
        raise ValueError("string outside of an entry")
    name, index = target
    if name == "msgid":
        entry.msgid += text
    elif name == "msgid_plural":
        entry.msgid_plural = (entry.msgid_plural or "") + text
    else:
        entry.msgstr[index] = entry.msgstr.get(index, "") + text


def compile_po(text: str) -> bytes:
    """The .mo file of these translations, as msgfmt would produce it (without hash table)."""
    messages: dict[bytes, bytes] = {}
    for entry in parse_po(text):
        if not entry.translated and entry.msgid:
            continue
        key = entry.msgid if entry.msgid_plural is None else f"{entry.msgid}\0{entry.msgid_plural}"
        value = "\0".join(entry.msgstr[index] for index in sorted(entry.msgstr))
        messages[key.encode("utf-8")] = value.encode("utf-8")
    keys = sorted(messages)
    header_size = 7 * 4
    originals_start = header_size
    translations_start = originals_start + 8 * len(keys)
    data_start = translations_start + 8 * len(keys)
    tables, data = [b"", b""], b""
    for table, strings in ((0, keys), (1, [messages[key] for key in keys])):
        for string in strings:
            tables[table] += struct.pack("<2I", len(string), data_start + len(data))
            data += string + b"\0"
    header = struct.pack("<7I", MO_MAGIC, 0, len(keys), originals_start, translations_start, 0, data_start)
    return header + tables[0] + tables[1] + data
