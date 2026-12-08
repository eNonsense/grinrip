"""Check of the external dependencies: commands and system libraries."""

import ctypes.util
import importlib.util
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from grinrip.config.settings import Config
from grinrip.i18n import N_


@dataclass(frozen=True)
class Dependency:
    """A required external tool, and the apt package that provides it."""

    name: str
    purpose: str  # marked with N_(), translated where it is shown
    package: str
    command: str | None = None  # command looked up in the PATH
    library: str | None = None  # library looked up by the linker
    python_module: str | None = None  # Python module installed by apt (not by pip)
    typelib: str | None = None  # GObject description of a library (for PyGObject)
    hint: str = ""  # extra action after installing the package (marked with N_())


BASE_DEPENDENCIES = (
    Dependency("HandBrakeCLI", N_("DVD encoding"), "handbrake-cli", command="HandBrakeCLI"),
    Dependency(
        "libdvdcss",
        N_("reading protected (commercial) DVDs"),
        "libdvd-pkg",
        library="dvdcss",
        hint=N_("then run: sudo dpkg-reconfigure libdvd-pkg"),
    ),
    Dependency("PyGObject", N_("grinrip's GTK windows"), "python3-gi", python_module="gi"),
    Dependency("GTK 3", N_("grinrip's GTK windows"), "gir1.2-gtk-3.0", typelib="Gtk-3.0"),
    Dependency("lsblk", N_("DVD volume name"), "util-linux", command="lsblk"),
    Dependency("eject", N_("DVD ejection"), "eject", command="eject"),
    Dependency("xfconf-query", N_("automatic launch setup"), "xfconf", command="xfconf-query"),
    Dependency("thunar-volman", N_("launch when a DVD is inserted"), "thunar-volman", command="thunar-volman"),
)

TRANSFER_DEPENDENCIES = {
    "rsync": (
        Dependency("rsync", N_("copy to the network disk"), "rsync", command="rsync"),
        Dependency("ssh", N_("connection to the network disk"), "openssh-client", command="ssh"),
    ),
    "scp": (
        Dependency("scp", N_("copy to the network disk"), "openssh-client", command="scp"),
        Dependency("sftp", N_("network disk check"), "openssh-client", command="sftp"),
    ),
    "sftp": (Dependency("sftp", N_("copy to the network disk"), "openssh-client", command="sftp"),),
}

FILE_MANAGER = Dependency("thunar", N_("opening the films folder"), "thunar", command="thunar")


def required_dependencies(config: Config) -> list[Dependency]:
    """List the dependencies needed with this configuration."""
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
    """Apt command that installs the missing packages (no duplicates, in order)."""
    packages = list(dict.fromkeys(dependency.package for dependency in missing))
    return ["sudo", "apt", "install", *packages]
