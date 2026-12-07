"""Avancement d'une copie, lu dans /proc : jusqu'où le processus a-t-il lu le fichier ?

sftp, scp et rsync n'affichent leur progression que dans un terminal. Linux, lui,
indique pour chaque fichier ouvert par un processus la position de lecture
(ligne « pos: » de /proc/PID/fdinfo/N), ce qui suffit pour une barre de progression.
"""

import os
from pathlib import Path

PROC = Path("/proc")


def read_fraction(pid: int, path: Path, proc: Path = PROC) -> float | None:
    """Part du fichier `path` déjà lue par le processus `pid` (0 à 1), ou None si inconnue.

    None : fichier pas (ou plus) ouvert par ce processus, ou processus terminé.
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
