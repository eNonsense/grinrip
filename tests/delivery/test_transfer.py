"""Tests de la copie vers le disque réseau (transfer.py), sans connexion réelle."""

import subprocess
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from grinrip.config.settings import TransferSettings
from grinrip.delivery import transfer
from grinrip.delivery.transfer import (
    TransferCommand, TransferError, build_command, check_command, check_remote, copy_file, sftp_quote,
)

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
    def test_port_is_given_to_every_method(self) -> None:
        for method in ("rsync", "scp", "sftp"):
            with self.subTest(method):
                command = build_command(replace(settings(method), port=2222), FILM)
                self.assertIn("Port=2222", " ".join(command.args))
        check = check_command(replace(settings("rsync"), port=2222))
        self.assertEqual(check.args[:7], ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "-o", "Port=2222"])

    def test_no_port_leaves_ssh_config_in_charge(self) -> None:
        self.assertNotIn("Port=", " ".join(build_command(settings("sftp"), FILM).args))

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


class CheckRemoteTest(unittest.TestCase):
    def test_sftp_and_scp_enter_the_folder(self) -> None:
        for method in ("sftp", "scp"):
            command = check_command(settings(method))
            self.assertEqual(command.args[0], "sftp")
            self.assertEqual(command.stdin, 'cd "/srv/video/grinrip/"\n')

    def test_rsync_tests_the_folder_with_ssh(self) -> None:
        command = check_command(TransferSettings(True, "rsync", "moi@nas", "/mes films"))
        self.assertEqual(command.args,
                         ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "moi@nas", "test -d '/mes films'"])

    def test_reachable(self) -> None:
        calls = []

        def run(args, **options):
            calls.append((args, options["input"]))
            return subprocess.CompletedProcess(args, 0, "", "")

        check_remote(settings("sftp"), run)
        self.assertEqual(calls[0][1], 'cd "/srv/video/grinrip/"\n')

    def test_unreachable_shows_the_last_error_line(self) -> None:
        def run(args, **options):
            return subprocess.CompletedProcess(args, 1, "", "Connecting...\nssh: connect to host myserver: No route to host\n")

        with self.assertRaisesRegex(TransferError, r"myserver:/srv/video/grinrip/ est injoignable \(ssh: connect"):
            check_remote(settings("sftp"), run)

    def test_connection_closed_is_not_the_cause(self) -> None:
        def run(args, **options):
            return subprocess.CompletedProcess(
                args, 255, "", "ssh: Could not resolve hostname nas: Name or service not known\r\nConnection closed\r\n")

        with self.assertRaisesRegex(TransferError, r"\(ssh: Could not resolve hostname nas: Name or service not known\)"):
            check_remote(settings("sftp"), run)

    def test_no_answer(self) -> None:
        def run(args, **options):
            raise subprocess.TimeoutExpired(args, options["timeout"])

        with self.assertRaisesRegex(TransferError, "ne répond pas"):
            check_remote(settings("sftp"), run)


class CopyFileTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.log = Path(self._tmp.name) / "transfer.log"
        self.started: list[TransferCommand] = []

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def copy(self, process: FakeCopy, on_progress=lambda fraction: True) -> None:
        def start(command: TransferCommand, log) -> FakeCopy:
            self.started.append(command)
            self.assertIsNotNone(log)  # la sortie de la commande va dans le journal
            return process

        copy_file(settings("sftp"), FILM, on_progress, self.log, start)

    def test_success(self) -> None:
        seen: list[float] = []
        self.copy(FakeCopy(0, polls=2), on_progress=lambda fraction: seen.append(fraction) or True)
        self.assertEqual(self.started[0].args[0], "sftp")
        self.assertEqual(seen, [0.0, 0.0])  # faux processus sans pid : avancement inconnu

    def test_failure(self) -> None:
        with self.assertRaisesRegex(TransferError, r"sftp a échoué \(code 1\) vers myserver"):
            self.copy(FakeCopy(1))

    def test_cancel_stops_the_copy(self) -> None:
        process = FakeCopy(0, polls=5)
        with self.assertRaisesRegex(TransferError, "annulée"):
            self.copy(process, on_progress=lambda fraction: False)
        self.assertTrue(process.terminated)

    def test_real_process_gets_the_sftp_script(self) -> None:
        """start_copy transmet le script sur l'entrée standard (ici à « cat », pas à sftp)."""
        with self.log.open("ab") as log:
            process = transfer.start_copy(TransferCommand(["cat"], "put a b\n"), log)
            self.assertEqual(process.wait(timeout=5), 0)
        self.assertEqual(self.log.read_text(), "put a b\n")


if __name__ == "__main__":
    unittest.main()
