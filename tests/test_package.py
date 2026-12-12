"""Tests of the Debian package files (debian/): consistent with the code."""

import re
import unittest
from pathlib import Path

from grinrip import __version__
from grinrip.system import deps
from grinrip.system.autorun import RIP_ENTRY_ID

DEBIAN = Path(__file__).resolve().parent.parent / "debian"
RECOMMENDED = {"libdvd-pkg", "rsync"}  # optional: protected DVDs, copy with rsync


def control_field(name: str) -> set[str]:
    """Package names of a relation field of debian/control (alternatives included, versions left out)."""
    text = (DEBIAN / "control").read_text(encoding="utf-8")
    match = re.search(rf"^{name}:(.*(?:\n[ \t].*)*)", text, re.MULTILINE)
    assert match, name
    names = set()
    for relation in re.split(r"[,|]", match[1]):
        package = relation.strip().split(" ")[0]
        if package and not package.startswith("${"):
            names.add(package)
    return names


class PackageTest(unittest.TestCase):
    def test_changelog_version_is_the_code_version(self) -> None:
        # A pre-release: 1.0.0-rc.1 in the code (semantic versioning), 1.0.0~rc.1 in
        # Debian, where "~" sorts before the release, so that 1.0.0 upgrades it.
        first_line = (DEBIAN / "changelog").read_text(encoding="utf-8").splitlines()[0]
        debian_version = re.match(r"grinrip \((.+?)\)", first_line)[1]
        self.assertEqual(debian_version, __version__.replace("-", "~", 1))

    def test_every_checked_dependency_is_declared(self) -> None:
        checked = {dependency.package for dependency in deps.BASE_DEPENDENCIES}
        for transfer in deps.TRANSFER_DEPENDENCIES.values():
            checked.update(dependency.package for dependency in transfer)
        depends, recommends = control_field("Depends"), control_field("Recommends")
        self.assertEqual(recommends, RECOMMENDED)
        self.assertEqual(checked - depends - recommends, {"util-linux"})  # essential: always installed

    def test_service_is_the_one_of_the_sources(self) -> None:
        self.assertEqual((DEBIAN / "grinrip.user.service").resolve(),
                         (DEBIAN.parent / "data" / "grinrip.service").resolve())

    def test_session_autostart_starts_the_service(self) -> None:
        """X11 desktops (Cinnamon, Xfce, MATE) do not start graphical-session.target: XDG autostart does it."""
        entry = DEBIAN.parent / "data" / "autostart" / "grinrip.desktop"
        self.assertIn("Exec=systemctl --user start grinrip.service\n", entry.read_text(encoding="utf-8"))
        self.assertIn("data/autostart/grinrip.desktop etc/xdg/autostart",
                      (DEBIAN / "grinrip.install").read_text(encoding="utf-8").splitlines())


    def test_desktop_entries_are_built_and_installed(self) -> None:
        """The menu entry and "Rip with grinrip" (video DVDs), written by tools/menu-entry.py."""
        self.assertIn("\tpython3 tools/menu-entry.py debian/build", (DEBIAN / "rules").read_text(encoding="utf-8"))
        installed = (DEBIAN / "grinrip.install").read_text(encoding="utf-8").splitlines()
        for entry in ("grinrip-config.desktop", RIP_ENTRY_ID):
            self.assertIn(f"debian/build/{entry} usr/share/applications", installed)


if __name__ == "__main__":
    unittest.main()
