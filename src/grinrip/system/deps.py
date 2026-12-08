"""Vérification des dépendances externes : commandes et bibliothèques système."""

import ctypes.util
import importlib.util
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from grinrip.config.settings import Config


@dataclass(frozen=True)
class Dependency:
    """Un outil externe nécessaire, et le paquet apt qui le fournit."""

    name: str
    purpose: str
    package: str
    command: str | None = None  # commande cherchée dans le PATH
    library: str | None = None  # bibliothèque cherchée par l'éditeur de liens
    python_module: str | None = None  # module Python installé par apt (pas par pip)
    typelib: str | None = None  # description GObject d'une bibliothèque (pour PyGObject)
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
    Dependency("PyGObject", "fenêtres GTK de grinrip", "python3-gi", python_module="gi"),
    Dependency("GTK 3", "fenêtres GTK de grinrip", "gir1.2-gtk-3.0", typelib="Gtk-3.0"),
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
    "scp": (
        Dependency("scp", "copie vers le disque réseau", "openssh-client", command="scp"),
        Dependency("sftp", "vérification du disque réseau", "openssh-client", command="sftp"),
    ),
    "sftp": (Dependency("sftp", "copie vers le disque réseau", "openssh-client", command="sftp"),),
}

FILE_MANAGER = Dependency("thunar", "ouverture du dossier des films", "thunar", command="thunar")


def required_dependencies(config: Config) -> list[Dependency]:
    """Liste les dépendances utiles avec cette configuration."""
    dependencies = list(BASE_DEPENDENCIES)
    if config.transfer.enabled:
        dependencies.extend(TRANSFER_DEPENDENCIES[config.transfer.method])
    if config.open_destination:
        dependencies.append(FILE_MANAGER)
    return dependencies


TYPELIB_DIRS = (Path("/usr/lib/x86_64-linux-gnu/girepository-1.0"), Path("/usr/lib/girepository-1.0"))


def find_python_module(name: str) -> str | None:
    spec = importlib.util.find_spec(name)
    return spec.origin if spec else None


def find_typelib(name: str) -> str | None:
    for directory in TYPELIB_DIRS:
        path = directory / f"{name}.typelib"
        if path.exists():
            return str(path)
    return None


def is_available(
    dependency: Dependency,
    which: Callable[[str], str | None] = shutil.which,
    find_library: Callable[[str], str | None] = ctypes.util.find_library,
    find_module: Callable[[str], str | None] = find_python_module,
    find_gir: Callable[[str], str | None] = find_typelib,
) -> bool:
    checks = ((dependency.command, which), (dependency.library, find_library),
              (dependency.python_module, find_module), (dependency.typelib, find_gir))
    return all(lookup(name) for name, lookup in checks if name)


def find_missing(dependencies: list[Dependency], **lookups: Callable[[str], str | None]) -> list[Dependency]:
    return [dependency for dependency in dependencies if not is_available(dependency, **lookups)]


def install_command(missing: list[Dependency]) -> list[str]:
    """Commande apt qui installe les paquets manquants (sans doublon, dans l'ordre)."""
    packages = list(dict.fromkeys(dependency.package for dependency in missing))
    return ["sudo", "apt", "install", *packages]
