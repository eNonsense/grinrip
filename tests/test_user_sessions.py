"""Tests of data/user-sessions.sh: the user service in the sessions open at installation.

The script runs with fake loginctl and systemctl first in the PATH: loginctl
answers from files describing the sessions, systemctl writes each call to a log.
"""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "data" / "user-sessions.sh"
FRENCH_PO = SCRIPT.parent.parent / "po" / "fr.po"


def french_locale_installed() -> bool:
    """gettext translates only under a real locale: C ignores LANGUAGE (the test containers)."""
    if not shutil.which("locale"):
        return False
    names = subprocess.run(["locale", "-a"], capture_output=True, text=True).stdout.lower().split()
    return "fr_fr.utf8" in names

FAKE_LOGINCTL = """#!/bin/sh
if [ "$1" = list-sessions ]; then cat "$FAKE/sessions"; exit 0; fi
# show-session ID --property=NAME --value
name="${3#--property=}"
cat "$FAKE/session-$2-$name"
"""

FAKE_SYSTEMCTL = """#!/bin/sh
machine="${2#--machine=}"
user="${machine%@}"
shift 2
echo "$user $*" >> "$FAKE/log"
case "$1" in
    show-environment) cat "$FAKE/env-$user" 2>/dev/null ;;
    is-enabled) [ ! -e "$FAKE/disabled-$user" ] ;;
esac
"""


class UserSessionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.fake = Path(self._tmp.name)
        bin_dir = self.fake / "bin"
        bin_dir.mkdir()
        for name, text in (("loginctl", FAKE_LOGINCTL), ("systemctl", FAKE_SYSTEMCTL)):
            (bin_dir / name).write_text(text)
            (bin_dir / name).chmod(0o755)
        # English, whatever the system language and the translation installed by the package.
        self.environ = {**os.environ, "FAKE": str(self.fake), "PATH": f"{bin_dir}:{os.environ['PATH']}",
                        "LANG": "C", "LANGUAGE": "", "LC_ALL": "C", "GRINRIP_LOCALE_DIR": str(self.fake / "locale")}
        self.sessions: list[str] = []

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def session(self, number: int, user: str, session_type: str, state: str = "active",
                display: str | None = "DISPLAY=:0") -> None:
        self.sessions.append(f"{number} 1000 {user} seat0 tty2")
        (self.fake / f"session-{number}-Type").write_text(session_type + "\n")
        (self.fake / f"session-{number}-State").write_text(state + "\n")
        if display:
            (self.fake / f"env-{user}").write_text(f"HOME=/home/{user}\n{display}\n")

    def run_script(self, action: str) -> tuple[str, list[str]]:
        (self.fake / "sessions").write_text("".join(line + "\n" for line in self.sessions))
        result = subprocess.run(["sh", str(SCRIPT), action], env=self.environ, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        log = self.fake / "log"
        return result.stdout, log.read_text().splitlines() if log.exists() else []

    def test_start_in_each_graphical_session(self) -> None:
        self.session(2, "alice", "wayland", display="WAYLAND_DISPLAY=wayland-0")
        self.session(3, "bob", "x11")
        self.session(4, "alice", "x11")  # a second session of the same user
        output, calls = self.run_script("start")
        self.assertEqual(output, "grinrip started for alice: insert a video DVD.\n"
                                 "grinrip started for bob: insert a video DVD.\n")
        self.assertEqual([call for call in calls if " start " in f" {call} "],
                         ["alice start grinrip.service", "bob start grinrip.service"])
        self.assertIn("alice daemon-reload", calls)

    def test_text_and_closing_sessions_are_left_alone(self) -> None:
        self.session(2, "alice", "tty")
        self.session(3, "bob", "x11", state="closing")
        output, calls = self.run_script("start")
        self.assertEqual(output, "grinrip will start at the next login.\n")
        self.assertEqual(calls, [])

    def test_no_start_without_display_or_when_disabled(self) -> None:
        self.session(2, "alice", "x11", display=None)
        self.session(3, "bob", "wayland")
        (self.fake / "disabled-bob").touch()
        output, calls = self.run_script("start")
        self.assertEqual(output, "grinrip will start at the next login.\n")
        self.assertFalse([call for call in calls if call.endswith(" start grinrip.service")])

    def test_restart_after_upgrade_only_if_running(self) -> None:
        self.session(2, "alice", "x11")
        output, calls = self.run_script("restart")
        self.assertEqual(output, "")
        self.assertEqual(calls, ["alice daemon-reload", "alice try-restart grinrip.service"])

    def test_stop_before_removal(self) -> None:
        self.session(2, "alice", "wayland")
        _, calls = self.run_script("stop")
        self.assertEqual(calls, ["alice stop grinrip.service"])

    @unittest.skipUnless(shutil.which("msgfmt") and shutil.which("gettext.sh") and french_locale_installed(),
                         "needs msgfmt, gettext.sh and the fr_FR.UTF-8 locale")
    def test_messages_in_the_language_of_the_installing_user(self) -> None:
        catalog = self.fake / "locale" / "fr" / "LC_MESSAGES"
        catalog.mkdir(parents=True)
        subprocess.run(["msgfmt", "-o", str(catalog / "grinrip.mo"), str(FRENCH_PO)], check=True)
        self.environ.update(LANG="fr_FR.UTF-8", LANGUAGE="", LC_ALL="", GRINRIP_LOCALE_DIR=str(self.fake / "locale"))
        self.session(2, "alice", "wayland")
        self.assertEqual(self.run_script("start")[0], "grinrip est lancé pour alice : insérez un DVD vidéo.\n")
        self.sessions.clear()
        self.assertEqual(self.run_script("start")[0], "grinrip se lancera à la prochaine ouverture de session.\n")

    def test_no_session(self) -> None:
        output, calls = self.run_script("start")
        self.assertEqual((output, calls), ("grinrip will start at the next login.\n", []))


if __name__ == "__main__":
    unittest.main()
