"""Reading and writing of Xfce settings with the xfconf-query command."""

import subprocess
from collections.abc import Callable

from grinrip.i18n import _

# Runs a command and returns (exit code, standard output).
Runner = Callable[[list[str]], tuple[int, str]]


def run_command(args: list[str]) -> tuple[int, str]:
    result = subprocess.run(args, capture_output=True, text=True, check=False)
    return result.returncode, result.stdout


class XfconfError(Exception):
    """Failure to write an Xfce setting."""


class Xfconf:
    """Access to xfconf properties; values are handled as text."""

    def __init__(self, run: Runner = run_command) -> None:
        self._run = run

    def get(self, channel: str, prop: str) -> str | None:
        """Return the value of the property, or None if it does not exist."""
        code, output = self._run(["xfconf-query", "-c", channel, "-p", prop])
        return output.rstrip("\n") if code == 0 else None

    def set(self, channel: str, prop: str, value_type: str, value: str) -> None:
        """Write the property (creating it if needed); value_type: bool, string…"""
        args = ["xfconf-query", "-c", channel, "-p", prop, "-n", "-t", value_type, "-s", value]
        self._check(args, _("cannot write {channel} {property}").format(channel=channel, property=prop))

    def reset(self, channel: str, prop: str) -> None:
        """Delete the property (back to the Xfce default behaviour)."""
        self._check(["xfconf-query", "-c", channel, "-p", prop, "-r"],
                    _("cannot delete {channel} {property}").format(channel=channel, property=prop))

    def _check(self, args: list[str], message: str) -> None:
        code, _ = self._run(args)
        if code != 0:
            raise XfconfError(message)
