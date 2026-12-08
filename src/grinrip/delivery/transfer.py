"""Copy of the encoded films to a network disk, with rsync, scp or sftp.

Authentication uses an SSH key. BatchMode forbids any prompt (password,
passphrase): grinrip runs without a terminal to answer it.
The local file is always kept, whether the copy succeeds or not.

Depending on the method, an incomplete file never gets the final name:
- rsync writes into a hidden temporary file, renamed at the end;
- sftp sends NAME.mkv.part then renames it (suits "sftp only" accounts);
- scp writes directly under the final name: an interrupted copy leaves a truncated file.
"""

import shlex
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import IO

from grinrip.config.settings import TransferSettings
from grinrip.delivery.read_progress import read_fraction
from grinrip.i18n import _

SSH_OPTIONS = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=20"]
POLL_SECONDS = 0.5
CHECK_TIMEOUT_SECONDS = 60


class TransferError(Exception):
    """Copy failure; the message is meant for the user."""


@dataclass(frozen=True)
class TransferCommand:
    args: list[str]
    stdin: str | None = None  # commands read by sftp


# Receives the share already copied (0 to 1); returns False to interrupt the copy.
CopyProgress = Callable[[float], bool]
# Starts the copy: (command, file to write its log into) → process.
Starter = Callable[[TransferCommand, IO[bytes] | None], subprocess.Popen]


def ssh_options(settings: TransferSettings) -> list[str]:
    """Options shared by ssh, scp, sftp and rsync; the port is forced only if it is set."""
    port = ["-o", f"Port={settings.port}"] if settings.port else []
    return [*SSH_OPTIONS, *port]


def remote_file(settings: TransferSettings, local: Path) -> str:
    return str(PurePosixPath(settings.remote_path) / local.name)


def build_command(settings: TransferSettings, local: Path) -> TransferCommand:
    target = remote_file(settings, local)
    if settings.method == "rsync":
        return TransferCommand(["rsync", "-e", "ssh " + " ".join(ssh_options(settings)), "--",
                                str(local), f"{settings.host}:{target}"])
    if settings.method == "scp":
        return TransferCommand(["scp", *ssh_options(settings), "--", str(local), f"{settings.host}:{target}"])
    partial = target + ".part"
    script = (f"put {sftp_quote(str(local))} {sftp_quote(partial)}\n"
              f"rename {sftp_quote(partial)} {sftp_quote(target)}\n")
    return TransferCommand(["sftp", *ssh_options(settings), "-b", "-", settings.host], script)


def check_command(settings: TransferSettings) -> TransferCommand:
    """Command that succeeds if the remote folder exists and the key-based connection works.

    rsync needs a remote shell: it is checked with ssh. For scp and sftp, the
    account may be restricted to SFTP: the folder is entered there with "cd".
    """
    if settings.method == "rsync":
        return TransferCommand(["ssh", *ssh_options(settings), settings.host,
                                "test -d " + shlex.quote(settings.remote_path)])
    return TransferCommand(["sftp", *ssh_options(settings), "-b", "-", settings.host],
                           f"cd {sftp_quote(settings.remote_path)}\n")


def check_remote(settings: TransferSettings, run: Callable[..., subprocess.CompletedProcess] = subprocess.run) -> None:
    """Check that the remote folder is reachable; raise TransferError otherwise."""
    command = check_command(settings)
    where = f"{settings.host}:{settings.remote_path}"  # without the port: more readable
    try:
        result = run(command.args, input=command.stdin or "", capture_output=True, text=True,
                     timeout=CHECK_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        raise TransferError(_("the network disk {place} is not responding.").format(place=where)) from None
    if result.returncode != 0:
        raise TransferError(_("the folder {place} is unreachable ({detail}).").format(
            place=where, detail=error_detail(result.stderr)))


def error_detail(stderr: str) -> str:
    """The useful error line of ssh or sftp; "Connection closed", which always follows, tells nothing."""
    lines = [line.strip() for line in stderr.splitlines() if line.strip()]
    useful = [line for line in lines if line != "Connection closed"]
    return (useful or lines or [_("no detail")])[-1]


def sftp_quote(text: str) -> str:
    """Argument of an sftp command, in double quotes (spaces, accents, quotes)."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def start_copy(command: TransferCommand, log: IO[bytes] | None) -> subprocess.Popen:
    process = subprocess.Popen(
        command.args, stdin=subprocess.PIPE if command.stdin else subprocess.DEVNULL,
        stdout=log or subprocess.DEVNULL, stderr=log or subprocess.DEVNULL,
    )
    if command.stdin and process.stdin:
        process.stdin.write(command.stdin.encode("utf-8"))
        process.stdin.close()
    return process


def copy_file(settings: TransferSettings, local: Path, on_progress: CopyProgress,
              log_path: Path | None = None, start: Starter = start_copy) -> None:
    """Copy `local` to the network disk; `on_progress` returns False to interrupt it."""
    log = log_path.open("ab") if log_path else None
    try:
        process = start(build_command(settings, local), log)
        copied = [0.0]  # the largest share read: the bar does not go back when the file is closed

        def tick() -> bool:
            copied[0] = max(copied[0], _read_fraction(process, local))
            return on_progress(copied[0])

        code = _wait(process, tick)
    finally:
        if log:
            log.close()
    if code is None:
        raise TransferError(_("copy cancelled"))
    if code != 0:
        raise TransferError(_("{method} to {host} failed (code {code}).").format(
            method=settings.method, host=settings.host, code=code))


def _read_fraction(process: subprocess.Popen, local: Path) -> float:
    """Share of the file read by the copy command; 0 if it has not opened it."""
    pid = getattr(process, "pid", None)
    fraction = read_fraction(pid, local) if isinstance(pid, int) else None
    return fraction if fraction is not None else 0.0


def _wait(process: subprocess.Popen, keep_going: Callable[[], bool]) -> int | None:
    """Exit code of the process, or None if it was interrupted."""
    while True:
        try:
            return process.wait(timeout=POLL_SECONDS)
        except subprocess.TimeoutExpired:
            if not keep_going():
                process.terminate()
                process.wait()
                return None
