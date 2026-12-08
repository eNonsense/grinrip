"""Nom des fichiers produits : nom du volume, numéro d'épisode, numéro si déjà existant.

L'encodage écrit dans un fichier temporaire « .part », renommé une fois terminé :
un encodage interrompu ne laisse jamais un fichier incomplet sous le nom final.
"""

from pathlib import Path

EXTENSION = ".mkv"
PARTIAL_SUFFIX = ".part"


def base_name(disc_name: str, episode: int | None = None) -> str:
    """« NOM » pour un film, « NOM_E01 » pour le premier épisode d'une série."""
    return f"{disc_name}_E{episode:02d}" if episode is not None else disc_name


def output_path(destination: Path, disc_name: str, episode: int | None = None) -> Path:
    """Premier chemin libre : NOM.mkv, puis NOM-2.mkv, NOM-3.mkv…

    Un chemin est occupé si le fichier final ou son fichier temporaire existe.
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
    """Fichier temporaire pendant l'encodage : NOM.mkv.part."""
    return path.with_name(path.name + PARTIAL_SUFFIX)
