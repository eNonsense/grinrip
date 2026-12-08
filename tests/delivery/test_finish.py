"""Tests de la fin du rip (delivery/finish.py) : dossier à ouvrir."""

import unittest
from dataclasses import replace
from pathlib import Path

from grinrip.config.settings import TransferSettings, load_config
from grinrip.delivery.finish import destination_location, open_destination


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

    def test_thunar_is_started(self) -> None:
        commands: list[list[str]] = []
        open_destination(config(), True, commands.append)
        self.assertEqual(commands, [["thunar", "sftp://moi@nas/srv/video/mes%20films"]])

    def test_missing_thunar_is_not_fatal(self) -> None:
        def missing(command: list[str]) -> None:
            raise FileNotFoundError("thunar")

        with self.assertLogs("grinrip", "WARNING"):
            open_destination(config(), False, missing)


if __name__ == "__main__":
    unittest.main()
