"""Tests de la vérification des dépendances (deps.py et check.py)."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from grinrip.config.settings import load_config
from grinrip.system import check
from grinrip.system.deps import (
    BASE_DEPENDENCIES,
    Dependency,
    find_missing,
    install_command,
    is_available,
    required_dependencies,
)

HANDBRAKE = Dependency("HandBrakeCLI", "encodage", "handbrake-cli", command="HandBrakeCLI")
DVDCSS = Dependency("libdvdcss", "déchiffrement", "libdvd-pkg", library="dvdcss", hint="reconfigurer")


def nothing_found(name: str) -> None:
    return None


def everything_found(name: str) -> str:
    return f"/usr/bin/{name}"


class DependencyTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def config(self, text: str = ""):
        path = self.dir / "config"
        path.write_text(text, encoding="utf-8")
        return load_config(path)

    def test_command_lookup_uses_real_path(self) -> None:
        tool = self.dir / "HandBrakeCLI"
        tool.write_text("#!/bin/sh\n")
        with mock.patch.dict(os.environ, {"PATH": str(self.dir)}):
            self.assertFalse(is_available(HANDBRAKE))
            tool.chmod(0o755)
            self.assertTrue(is_available(HANDBRAKE))

    def test_library_lookup(self) -> None:
        self.assertFalse(is_available(DVDCSS, find_library=nothing_found))
        self.assertTrue(is_available(DVDCSS, find_library=everything_found))

    def test_python_module_and_typelib_lookup(self) -> None:
        gi = Dependency("PyGObject", "fenêtres", "python3-gi", python_module="gi")
        gtk = Dependency("GTK 3", "fenêtres", "gir1.2-gtk-3.0", typelib="Gtk-3.0")
        self.assertFalse(is_available(gi, find_module=nothing_found))
        self.assertTrue(is_available(gi, find_module=everything_found))
        self.assertFalse(is_available(gtk, find_gir=nothing_found))
        self.assertTrue(is_available(gtk, find_gir=everything_found))
        self.assertTrue(is_available(Dependency("json", "test", "python3", python_module="json")))
        self.assertFalse(is_available(Dependency("x", "test", "x", python_module="module_qui_n_existe_pas")))

    def test_find_missing(self) -> None:
        missing = find_missing([HANDBRAKE, DVDCSS], which=nothing_found, find_library=everything_found)
        self.assertEqual(missing, [HANDBRAKE])

    def test_transfer_tools_only_when_enabled(self) -> None:
        self.assertEqual(required_dependencies(self.config("[general]\nopen_destination = no\n")),
                         list(BASE_DEPENDENCIES))
        self.assertIn("thunar", [d.name for d in required_dependencies(self.config())])
        enabled = "[transfer]\nenabled = yes\nhost = moi@nas\nremote_path = /films\n"
        rsync_names = [d.name for d in required_dependencies(self.config(enabled))]
        self.assertIn("rsync", rsync_names)
        self.assertIn("ssh", rsync_names)
        scp_names = [d.name for d in required_dependencies(self.config(enabled + "method = scp\n"))]
        self.assertIn("scp", scp_names)
        self.assertNotIn("rsync", scp_names)

    def test_install_command_without_duplicates(self) -> None:
        ssh = Dependency("ssh", "connexion", "openssh-client", command="ssh")
        scp = Dependency("scp", "copie", "openssh-client", command="scp")
        self.assertEqual(
            install_command([HANDBRAKE, ssh, scp]),
            ["sudo", "apt", "install", "handbrake-cli", "openssh-client"],
        )


class CheckCommandTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / "config"
        self.lines: list[str] = []

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_check(self, missing: list[Dependency]) -> int:
        with mock.patch.object(check, "find_missing", return_value=missing):
            return check.run_check(self.path, out=self.lines.append)

    def test_all_present(self) -> None:
        self.assertEqual(self.run_check([]), check.EXIT_OK)
        self.assertIn("Tout est en place.", self.lines)

    def test_missing_shows_install_command_and_hint(self) -> None:
        self.assertEqual(self.run_check([HANDBRAKE, DVDCSS]), check.EXIT_MISSING)
        self.assertIn("  sudo apt install handbrake-cli libdvd-pkg", self.lines)
        self.assertIn("  reconfigurer", self.lines)

    def test_invalid_config(self) -> None:
        self.path.write_text("[general]\ndialog_timeout = vingt\n", encoding="utf-8")
        self.assertEqual(self.run_check([]), check.EXIT_BAD_CONFIG)
        self.assertTrue(self.lines[0].startswith("Configuration invalide"))


if __name__ == "__main__":
    unittest.main()
