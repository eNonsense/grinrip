"""Tests de la copie vers le disque réseau (transfer.py), sans connexion réelle."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from grinrip import transfer
from grinrip.config import TransferSettings
from grinrip.transfer import TransferCommand, TransferError, build_command, copy_file, sftp_quote

FILM = Path("/home/moi/Vidéos/grinrip/LE FILM.mkv")


def settings(method: str) -> TransferSettings:
    return TransferSettings(enabled=True, method=method, host="myserver", remote_path="/srv/video/grinrip/")


class FakeCopy:
    """Faux processus de copie : se termine avec `code` après `polls` attentes."""

    def __init__(self, code: int, polls: int = 0) -> None:
        self.code = code
        self.polls = polls
        self.terminated = False

    def wait(self, timeout: float | None = None) -> int:
        if self.terminated:
            return -15
        if self.polls > 0:
            self.polls -= 1
            raise subprocess.TimeoutExpired("copie", timeout or 0)
        return self.code

    def terminate(self) -> None:
        self.terminated = True


class BuildCommandTest(unittest.TestCase):
    def test_rsync(self) -> None:
        command = build_command(settings("rsync"), FILM)
        self.assertEqual(command.args, [
            "rsync", "-e", "ssh -o BatchMode=yes -o ConnectTimeout=20", "--",
            str(FILM), "myserver:/srv/video/grinrip/LE FILM.mkv",
        ])
        self.assertIsNone(command.stdin)

    def test_scp(self) -> None:
        command = build_command(settings("scp"), FILM)
        self.assertEqual(command.args, [
            "scp", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "--",
            str(FILM), "myserver:/srv/video/grinrip/LE FILM.mkv",
        ])

    def test_sftp_sends_a_partial_file_then_renames_it(self) -> None:
        command = build_command(settings("sftp"), FILM)
        self.assertEqual(command.args,
                         ["sftp", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "-b", "-", "myserver"])
        self.assertEqual(command.stdin, (
            f'put "{FILM}" "/srv/video/grinrip/LE FILM.mkv.part"\n'
            'rename "/srv/video/grinrip/LE FILM.mkv.part" "/srv/video/grinrip/LE FILM.mkv"\n'
        ))

    def test_sftp_quote(self) -> None:
        self.assertEqual(sftp_quote('dit "bonjour" \\ fin'), '"dit \\"bonjour\\" \\\\ fin"')


class CopyFileTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.log = Path(self._tmp.name) / "transfer.log"
        self.started: list[TransferCommand] = []

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def copy(self, process: FakeCopy, keep_going=lambda: True) -> None:
        def start(command: TransferCommand, log) -> FakeCopy:
            self.started.append(command)
            self.assertIsNotNone(log)  # la sortie de la commande va dans le journal
            return process

        copy_file(settings("sftp"), FILM, keep_going, self.log, start)

    def test_success(self) -> None:
        self.copy(FakeCopy(0, polls=2))
        self.assertEqual(self.started[0].args[0], "sftp")

    def test_failure(self) -> None:
        with self.assertRaisesRegex(TransferError, r"sftp a échoué \(code 1\) vers myserver"):
            self.copy(FakeCopy(1))

    def test_cancel_stops_the_copy(self) -> None:
        process = FakeCopy(0, polls=5)
        with self.assertRaisesRegex(TransferError, "annulée"):
            self.copy(process, keep_going=lambda: False)
        self.assertTrue(process.terminated)

    def test_real_process_gets_the_sftp_script(self) -> None:
        """start_copy transmet le script sur l'entrée standard (ici à « cat », pas à sftp)."""
        with self.log.open("ab") as log:
            process = transfer.start_copy(TransferCommand(["cat"], "put a b\n"), log)
            self.assertEqual(process.wait(timeout=5), 0)
        self.assertEqual(self.log.read_text(), "put a b\n")


if __name__ == "__main__":
    unittest.main()
