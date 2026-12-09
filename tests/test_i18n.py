"""Tests of the translation (i18n.py, po_file.py) and of the French catalog po/fr.po."""

import ast
import gettext
import io
import re
import shutil
import string
import subprocess
import tempfile
import unittest
from pathlib import Path

from grinrip import i18n
from grinrip.i18n import candidates, load_translations, requested_languages
from grinrip.po_file import compile_po, parse_po

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "src" / "grinrip"
SHELL_SCRIPTS = sorted((ROOT / "data").glob("*.sh"))  # messages in eval_gettext "…"
FRENCH_PO = ROOT / "po" / "fr.po"
MARKERS = {"_": 1, "N_": 1, "ngettext": 2}  # function → number of leading literal arguments

# French left in a string of the code: accented letters, guillemets or common French words.
FRENCH = re.compile(r"[àâçéèêëîïôûùüÿœÀÉÈÊ«»]|\b(le|la|les|des|du|une|est|pour|avec|dans|sur|pas|vous|votre)\b")
# Strings of the code that may stay French: data, not messages.
FRENCH_ALLOWED = {"est"}  # ISO 639-2 code of Estonian (tracks/langcodes.py)
COUNTDOWN = ("Without an answer, the rip starts in {count} second.",
             "Without an answer, the rip starts in {count} seconds.")


def marked_messages() -> dict[str, tuple[str | None, Path]]:
    """Messages wrapped in _(), N_() or ngettext() in the sources: msgid → (plural msgid, file)."""
    found: dict[str, tuple[str | None, Path]] = {}
    for path in sorted(SOURCES.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in MARKERS:
                texts = [argument.value for argument in node.args[:MARKERS[node.func.id]]
                         if isinstance(argument, ast.Constant) and isinstance(argument.value, str)]
                if texts:
                    found.setdefault(texts[0], (texts[1] if len(texts) > 1 else None, path))
    for path in SHELL_SCRIPTS:
        for message in re.findall(r'eval_gettext "((?:[^"\\]|\\.)*)"', path.read_text(encoding="utf-8")):
            found.setdefault(message.replace("\\$", "$"), (None, path))
    return found


def unmarked_strings(path: Path) -> list[tuple[int, str]]:
    """String constants of a file that are neither docstrings nor marked messages."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    skipped: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                skipped.add(id(first.value))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in MARKERS:
            skipped.update(id(argument) for argument in node.args)
    return [(node.lineno, node.value) for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skipped]


def placeholders(text: str) -> set[str]:
    """Named placeholders: {name} in Python messages, $name in shell ones."""
    if "$" in text:
        return set(re.findall(r"\$(\w+)", text))
    return {name for _, name, _, _ in string.Formatter().parse(text) if name is not None}


def french() -> gettext.GNUTranslations:
    return gettext.GNUTranslations(io.BytesIO(compile_po(FRENCH_PO.read_text(encoding="utf-8"))))


class LanguageChoiceTest(unittest.TestCase):
    def test_first_variable_set_wins_like_gettext(self) -> None:
        self.assertEqual(requested_languages({"LANG": "fr_FR.UTF-8"}), ["fr_FR.UTF-8"])
        self.assertEqual(requested_languages({"LANGUAGE": "en:fr", "LANG": "fr_FR.UTF-8"}), ["en", "fr"])
        self.assertEqual(requested_languages({"LANGUAGE": "", "LC_ALL": "C", "LANG": "fr_FR.UTF-8"}), ["C"])
        self.assertEqual(requested_languages({}), [])

    def test_candidates_drop_the_encoding_then_the_country(self) -> None:
        self.assertEqual(candidates(["fr_FR.UTF-8"]), ["fr_FR", "fr"])
        self.assertEqual(candidates(["de_DE@euro", "fr"]), ["de_DE", "de", "fr"])

    def test_french_from_the_sources(self) -> None:
        translations = load_translations(["fr_FR.UTF-8"])
        self.assertEqual(translations.ngettext(*COUNTDOWN, 2), "Sans réponse, le rip démarre dans {count} secondes.")

    def test_english_and_c_are_not_translated(self) -> None:
        for language in ("en_US.UTF-8", "C", "POSIX"):
            with self.subTest(language=language):
                self.assertIsInstance(load_translations([language]), gettext.NullTranslations)
                self.assertNotIsInstance(load_translations([language]), gettext.GNUTranslations)

    def test_c_stops_the_search(self) -> None:
        self.assertNotIsInstance(load_translations(["C", "fr"]), gettext.GNUTranslations)

    def test_installed_translations_are_used_without_sources(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            locale = Path(tmp) / "locale"
            (locale / "fr" / "LC_MESSAGES").mkdir(parents=True)
            (locale / "fr" / "LC_MESSAGES" / "grinrip.mo").write_bytes(compile_po(FRENCH_PO.read_text("utf-8")))
            translations = load_translations(["fr_FR"], po_dir=Path(tmp) / "absent", locale_dir=locale)
        self.assertEqual(translations.ngettext(*COUNTDOWN, 1), "Sans réponse, le rip démarre dans {count} seconde.")

    def test_use_language_switches_the_messages(self) -> None:
        try:
            i18n.use_language("fr")
            self.assertEqual(i18n.ngettext(*COUNTDOWN, 0), "Sans réponse, le rip démarre dans {count} seconde.")
            i18n.use_language("en")
            self.assertEqual(i18n._("Grinrip"), "Grinrip")
            self.assertEqual(i18n.ngettext(*COUNTDOWN, 0), COUNTDOWN[1])
        finally:
            i18n.use_language("C")


class PoFileTest(unittest.TestCase):
    def test_parse_plural_and_continued_strings(self) -> None:
        entries = parse_po('msgid "a"\n"b"\nmsgid_plural "ab"\nmsgstr[0] "x"\nmsgstr[1] "y"\n\n'
                           '#, fuzzy\nmsgid "c"\nmsgstr "d"\n')
        self.assertEqual((entries[0].msgid, entries[0].msgid_plural, entries[0].msgstr), ("ab", "ab", {0: "x", 1: "y"}))
        self.assertTrue(entries[1].fuzzy)
        self.assertFalse(entries[1].translated)

    @unittest.skipIf(shutil.which("msgfmt") is None, "msgfmt is not installed")
    def test_same_result_as_msgfmt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mo = Path(tmp) / "fr.mo"
            subprocess.run(["msgfmt", "--check-format", "-o", str(mo), str(FRENCH_PO)], check=True)
            reference = gettext.GNUTranslations(io.BytesIO(mo.read_bytes()))
        ours = french()
        for entry in parse_po(FRENCH_PO.read_text(encoding="utf-8")):
            if not entry.msgid:
                continue  # header: msgfmt leaves out some of its fields
            if entry.msgid_plural is None:
                self.assertEqual(ours.gettext(entry.msgid), reference.gettext(entry.msgid))
            else:
                for count in (0, 1, 2):
                    self.assertEqual(ours.ngettext(entry.msgid, entry.msgid_plural, count),
                                     reference.ngettext(entry.msgid, entry.msgid_plural, count))


class FrenchCatalogTest(unittest.TestCase):
    def setUp(self) -> None:
        self.entries = {entry.msgid: entry for entry in parse_po(FRENCH_PO.read_text(encoding="utf-8")) if entry.msgid}

    def test_every_marked_message_is_translated(self) -> None:
        for message, (plural, path) in marked_messages().items():
            with self.subTest(message=message, file=path.name):
                self.assertTrue(message in self.entries, "missing from po/fr.po: run tools/update-po.sh")
                self.assertEqual(self.entries[message].msgid_plural, plural)
                self.assertTrue(self.entries[message].translated, "not translated in po/fr.po")

    def test_no_obsolete_translation(self) -> None:
        self.assertEqual(set(self.entries) - set(marked_messages()), set())

    def test_translations_keep_the_placeholders(self) -> None:
        for entry in self.entries.values():
            sources = [entry.msgid] + ([entry.msgid_plural] if entry.msgid_plural else [])
            for text in entry.msgstr.values():
                with self.subTest(msgid=entry.msgid):
                    self.assertEqual(placeholders(text), set().union(*map(placeholders, sources)))

    def test_no_french_left_outside_the_translations(self) -> None:
        left = [f"{path.relative_to(ROOT)}:{line}: {text!r}"
                for path in sorted(SOURCES.rglob("*.py")) for line, text in unmarked_strings(path)
                if FRENCH.search(text) and text not in FRENCH_ALLOWED]
        self.assertEqual(left, [], "French strings not wrapped in _():\n" + "\n".join(left))


if __name__ == "__main__":
    unittest.main()
