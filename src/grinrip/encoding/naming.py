"""Name of the output files: volume name, episode number, number if it already exists.

The encoding writes into a temporary ".part" file, renamed once done: an
interrupted encoding never leaves an incomplete file under the final name.
"""

from pathlib import Path

EXTENSION = ".mkv"
PARTIAL_SUFFIX = ".part"


def base_name(disc_name: str, episode: int | None = None) -> str:
    """Return "NAME" for a film, "NAME_E01" for the first episode of a series."""
    return f"{disc_name}_E{episode:02d}" if episode is not None else disc_name


def output_path(destination: Path, disc_name: str, episode: int | None = None) -> Path:
    """First free path: NAME.mkv, then NAME-2.mkv, NAME-3.mkv…

    A path is taken if the final file or its temporary file exists.
    """
    base = base_name(disc_name, episode)
    number = 1
    while True:
        name = base if number == 1 else f"{base}-{number}"
        path = destination / f"{name}{EXTENSION}"
        if not path.exists() and not partial_path(path).exists():
            return path
        number += 1


def partial_path(path: Path) -> Path:
    """Temporary file during encoding: NAME.mkv.part."""
    return path.with_name(path.name + PARTIAL_SUFFIX)
