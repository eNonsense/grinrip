"""Name of the output files: film name, episode number, number if it already exists.

The film name is proposed from TMDb, "Title (year)" in the user's language,
otherwise it is the volume name; the user can change it in the rip question.

The encoding writes into a temporary ".part" file, renamed once done: an
interrupted encoding never leaves an incomplete file under the final name.
"""

import re
from pathlib import Path

from grinrip.tracks.tmdb import TmdbMatch

EXTENSION = ".mkv"
PARTIAL_SUFFIX = ".part"
MAX_LENGTH = 200  # characters, well below the 255 bytes of a file name, extension and number included


def proposed_name(match: TmdbMatch | None, disc_name: str) -> str:
    """"Affreux, sales et méchants (1976)" from TMDb; the volume name without a match."""
    if match is None or not clean_name(match.title):
        return disc_name
    return f"{match.title} ({match.year})" if match.year else match.title


def clean_name(name: str) -> str:
    """Name usable for a file, also on a Windows share: no "/", ":" or other reserved character."""
    name = re.sub(r"\s+", " ", name)  # tabs and line breaks too
    name = re.sub(r"\s*:\s*", " - ", name)  # "Star Wars : Épisode VI" → "Star Wars - Épisode VI"
    name = re.sub(r"[/\\|]", "-", name)
    name = re.sub(r'[\x00-\x1f*?"<>]', "", name)
    name = re.sub(r"\s+", " ", name).strip(" .")  # a final dot or space is not allowed on Windows
    return name[:MAX_LENGTH].strip(" .")


def base_name(film_name: str, episode: int | None = None) -> str:
    """Return "NAME" for a film, "NAME - E01" for the first episode of a series."""
    return f"{film_name} - E{episode:02d}" if episode is not None else film_name


def output_path(destination: Path, film_name: str, episode: int | None = None) -> Path:
    """First free path: NAME.mkv, then NAME-2.mkv, NAME-3.mkv…

    A path is taken if the final file or its temporary file exists.
    """
    base = base_name(film_name, episode)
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
