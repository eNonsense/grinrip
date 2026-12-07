"""Vérification des dépendances externes : commandes et bibliothèques système."""

import ctypes.util
import shutil
from collections.abc import Callable
from dataclasses import dataclass

from grinrip.config import Config


@dataclass(frozen=True)
class Dependency:
    """Un outil externe nécessaire, et le paquet apt qui le fournit."""

    name: str
    purpose: str
    package: str
    command: str | None = None  # commande cherchée dans le PATH
    library: str | None = None  # bibliothèque cherchée par l'éditeur de liens
    hint: str = ""  # action supplémentaire après l'installation du paquet


BASE_DEPENDENCIES = (
    Dependency("HandBrakeCLI", "encodage des DVD", "handbrake-cli", command="HandBrakeCLI"),
    Dependency(
        "libdvdcss",
        "lecture des DVD du commerce (protégés)",
        "libdvd-pkg",
        library="dvdcss",
        hint="puis lancer : sudo dpkg-reconfigure libdvd-pkg",
    ),
    Dependency("zenity", "boîtes de dialogue", "zenity", command="zenity"),
    Dependency("lsblk", "nom du volume du DVD", "util-linux", command="lsblk"),
    Dependency("eject", "éjection du DVD", "eject", command="eject"),
    Dependency("xfconf-query", "réglage du lancement automatique", "xfconf", command="xfconf-query"),
    Dependency("thunar-volman", "lancement à l'insertion du DVD", "thunar-volman", command="thunar-volman"),
)

TRANSFER_DEPENDENCIES = {
    "rsync": (
        Dependency("rsync", "copie vers le disque réseau", "rsync", command="rsync"),
        Dependency("ssh", "connexion au disque réseau", "openssh-client", command="ssh"),
    ),
    "scp": (Dependency("scp", "copie vers le disque réseau", "openssh-client", command="scp"),),
}


def required_dependencies(config: Config) -> list[Dependency]:
    """Liste les dépendances utiles avec cette configuration."""
    dependencies = list(BASE_DEPENDENCIES)
    if config.transfer.enabled:
        dependencies.extend(TRANSFER_DEPENDENCIES[config.transfer.method])
    return dependencies


def is_available(
    dependency: Dependency,
    which: Callable[[str], str | None] = shutil.which,
    find_library: Callable[[str], str | None] = ctypes.util.find_library,
) -> bool:
    if dependency.command and not which(dependency.command):
        return False
    if dependency.library and not find_library(dependency.library):
        return False
    return True


def find_missing(dependencies: list[Dependency], **lookups: Callable[[str], str | None]) -> list[Dependency]:
    return [dependency for dependency in dependencies if not is_available(dependency, **lookups)]


def install_command(missing: list[Dependency]) -> list[str]:
    """Commande apt qui installe les paquets manquants (sans doublon, dans l'ordre)."""
    packages = list(dict.fromkeys(dependency.package for dependency in missing))
    return ["sudo", "apt", "install", *packages]
