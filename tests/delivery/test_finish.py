"""Tests of the end of the rip (delivery/finish.py): folder to open; Thunar (system/file_manager.py)."""

import unittest
from dataclasses import replace
from pathlib import Path

from grinrip.config.settings import TransferSettings, load_config
from grinrip.delivery.finish import destination_location, open_destination
from grinrip.system.file_manager import Thunar
from tests.fakes import FakeFileManager


def config(remote_path: str = "/srv/video/mes films"):
    base = load_config(Path("/fichier/qui/n/existe/pas"))
    return replace(base, destination=Path("/home/moi/Vidéos/grinrip"),
                   transfer=TransferSettings(True, "sftp", "moi@nas", remote_path))


class DestinationTest(unittest.TestCase):
    def test_local_folder(self) -> None:
        self.assertEqual(destination_location(config(), copied=False), "/home/moi/Vidéos/grinrip")

    def test_remote_folder_is_an_sftp_address(self) -> None:
        self.assertEqual(destination_location(config(), copied=True), "sftp://moi@nas/srv/video/mes%20films")

    def test_remote_folder_with_a_port(self) -> None:
        settings = replace(config().transfer, port=2222)
        self.assertEqual(destination_location(replace(config(), transfer=settings), copied=True),
                         "sftp://moi@nas:2222/srv/video/mes%20films")

    def test_folder_is_opened(self) -> None:
        file_manager = FakeFileManager()
        open_destination(config(), True, file_manager)
        self.assertEqual(file_manager.opened, ["sftp://moi@nas/srv/video/mes%20films"])

    def test_missing_file_manager_is_not_fatal(self) -> None:
        file_manager = FakeFileManager()
        file_manager.error = FileNotFoundError("thunar")
        with self.assertLogs("grinrip", "WARNING"):
            open_destination(config(), False, file_manager)

    def test_thunar_is_started(self) -> None:
        commands: list[list[str]] = []
        Thunar(commands.append).open_folder("sftp://moi@nas/films")
        self.assertEqual(commands, [["thunar", "sftp://moi@nas/films"]])


if __name__ == "__main__":
    unittest.main()
