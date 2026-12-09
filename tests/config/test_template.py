"""Tests of the default configuration file (template.py): the videos folder."""

import contextlib
import os
import tempfile
import unittest
from collections.abc import Iterator
from pathlib import Path
from unittest import mock

from grinrip.config.template import USER_DIRS, default_config_text, videos_folder


@contextlib.contextmanager
def french_home() -> Iterator[Path]:
    """Temporary home folder (HOME) whose videos folder is ~/Vidéos."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_user_dirs(home, 'XDG_VIDEOS_DIR="$HOME/Vidéos"\n')
        with mock.patch.dict(os.environ, {"HOME": str(home)}):
            yield home


def write_user_dirs(home: Path, text: str) -> None:
    (home / USER_DIRS).parent.mkdir(parents=True, exist_ok=True)
    (home / USER_DIRS).write_text(text, encoding="utf-8")


class VideosFolderTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.home = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_folder_of_the_user_dirs_file(self) -> None:
        write_user_dirs(self.home, '# comment\nXDG_MUSIC_DIR="$HOME/Musique"\nXDG_VIDEOS_DIR="$HOME/Vidéos/"\n')
        self.assertEqual(videos_folder(self.home), "~/Vidéos")

    def test_folder_outside_the_home_folder(self) -> None:
        write_user_dirs(self.home, 'XDG_VIDEOS_DIR="/media/films"\n')
        self.assertEqual(videos_folder(self.home), "/media/films")

    def test_english_folder_without_user_dirs_file(self) -> None:
        self.assertEqual(videos_folder(self.home), "~/Videos")

    def test_english_folder_when_videos_dir_is_the_home_folder(self) -> None:
        write_user_dirs(self.home, 'XDG_VIDEOS_DIR="$HOME/"\n')
        self.assertEqual(videos_folder(self.home), "~/Videos")

    def test_destination_of_the_default_file(self) -> None:
        with french_home() as home:
            self.assertIn("destination = ~/Vidéos/grinrip", default_config_text(home))


if __name__ == "__main__":
    unittest.main()
