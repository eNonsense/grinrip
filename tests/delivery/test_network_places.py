"""Tests of the network disks known to Thunar (network_places.py), without GVFS."""

import tempfile
import unittest
from pathlib import Path

from grinrip.delivery.network_places import (BOOKMARKED, MOUNTED, NetworkPlace, bookmarked_places, known_places,
                                             place_from_uri)

BOOKMARKS = """\
file:///home/moi/Documents
sftp://myserver/srv/video/grinrip Films sur myserver
sftp://moi@nas:2222/films%20HD/
smb://nas/partage Partage Windows
ssh://192.0.2.30/
"""


class PlaceFromUriTest(unittest.TestCase):
    def test_host_alias_and_path(self) -> None:
        self.assertEqual(place_from_uri("sftp://myserver/srv/video/", BOOKMARKED),
                         NetworkPlace("Bookmark: myserver:/srv/video", "myserver", "/srv/video"))

    def test_user_port_and_escaped_path(self) -> None:
        place = place_from_uri("sftp://moi@nas:2222/mes%20films", MOUNTED)
        self.assertEqual((place.host, place.port, place.remote_path), ("moi@nas", 2222, "/mes films"))
        self.assertEqual(place.label, "Mounted: moi@nas:2222:/mes films")

    def test_root_and_name(self) -> None:
        place = place_from_uri("ssh://192.0.2.30", BOOKMARKED, "Serveur")
        self.assertEqual((place.remote_path, place.label), ("/", "Bookmark: Serveur — 192.0.2.30:/"))

    def test_other_addresses_are_ignored(self) -> None:
        for uri in ("file:///home", "smb://nas/partage", "sftp:///sans-serveur", "sftp://nas:abc/"):
            with self.subTest(uri):
                self.assertIsNone(place_from_uri(uri, BOOKMARKED))


class KnownPlacesTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.bookmarks = Path(self._tmp.name) / "bookmarks"
        self.bookmarks.write_text(BOOKMARKS, encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_only_ssh_bookmarks(self) -> None:
        labels = [place.label for place in bookmarked_places(self.bookmarks)]
        self.assertEqual(labels, ["Bookmark: Films sur myserver — myserver:/srv/video/grinrip",
                                  "Bookmark: moi@nas:2222:/films HD", "Bookmark: 192.0.2.30:/"])

    def test_missing_bookmarks_file(self) -> None:
        self.assertEqual(bookmarked_places(Path(self._tmp.name) / "absent"), [])

    def test_mounted_first_and_bookmarked_mount_listed_once(self) -> None:
        mounted = [("myserver", "sftp://myserver/srv/video/grinrip/"), ("clé USB", "file:///media/moi/CLE")]
        labels = [place.label for place in known_places(self.bookmarks, mounted)]
        self.assertEqual(labels, ["Mounted and bookmarked: myserver:/srv/video/grinrip",
                                  "Bookmark: moi@nas:2222:/films HD", "Bookmark: 192.0.2.30:/"])


if __name__ == "__main__":
    unittest.main()
