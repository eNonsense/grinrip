"""Hosts declared in ~/.ssh/config: the servers set up for a key-based copy.

Only exact names are kept: "Host *" and the patterns with "*", "?" or "!"
describe groups of servers, not one server to choose. "Include" files are
read too (relative to ~/.ssh, wildcards allowed), as ssh does.
"""

import glob
import os
import shlex
from pathlib import Path

DEFAULT_SSH_CONFIG = Path.home() / ".ssh" / "config"
MAX_INCLUDE_DEPTH = 16  # the same limit as ssh, against include loops


def ssh_hosts(config: Path = DEFAULT_SSH_CONFIG) -> list[str]:
    """Names of the hosts declared in the file and its includes, in order, without duplicates."""
    hosts: list[str] = []
    _read(config, config.parent, hosts, depth=0)
    return list(dict.fromkeys(hosts))


def _read(path: Path, ssh_dir: Path, hosts: list[str], depth: int) -> None:
    if depth > MAX_INCLUDE_DEPTH:
        return
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return
    for line in lines:
        keyword, arguments = _split(line)
        if keyword == "host":
            hosts.extend(name for name in arguments if not any(char in name for char in "*?!"))
        elif keyword == "include":
            for pattern in arguments:
                for included in _expand(pattern, ssh_dir):
                    _read(included, ssh_dir, hosts, depth + 1)


def _split(line: str) -> tuple[str, list[str]]:
    """Keyword (lower case) and arguments of a line: "Host a b", "Host=a", quotes allowed."""
    line = line.strip()
    if not line or line.startswith("#"):
        return "", []
    keyword, _, rest = line.replace("=", " ", 1).partition(" ")
    try:
        return keyword.lower(), shlex.split(rest, comments=True)
    except ValueError:
        return "", []


def _expand(pattern: str, ssh_dir: Path) -> list[Path]:
    path = os.path.expanduser(pattern)
    if not os.path.isabs(path):
        path = str(ssh_dir / path)
    return [Path(match) for match in sorted(glob.glob(path))]
