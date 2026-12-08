"""Progress of a copy, read in /proc: how far has the process read the file?

sftp, scp and rsync show their progress only in a terminal. Linux, however,
gives for each file opened by a process the read position
("pos:" line of /proc/PID/fdinfo/N), which is enough for a progress bar.
"""

import os
from pathlib import Path

PROC = Path("/proc")


def read_fraction(pid: int, path: Path, proc: Path = PROC) -> float | None:
    """Share of the file `path` already read by the process `pid` (0 to 1), or None if unknown.

    None: file not (or no longer) opened by this process, or process finished.
    """
    try:
        size = path.stat().st_size
        target = str(path.resolve())
        for fd in (proc / str(pid) / "fd").iterdir():
            if os.readlink(fd) == target:
                return min(1.0, _position(proc / str(pid) / "fdinfo" / fd.name) / size) if size else 1.0
    except OSError:
        return None
    return None


def _position(fdinfo: Path) -> int:
    for line in fdinfo.read_text().splitlines():
        if line.startswith("pos:"):
            return int(line.split()[1])
    return 0
