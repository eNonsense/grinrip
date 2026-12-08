"""Commande check : vérifie la configuration et les dépendances, et l'affiche."""

from collections.abc import Callable
from pathlib import Path

from grinrip.config.settings import Config, ConfigError, load_config
from grinrip.system.deps import Dependency, find_missing, install_command, required_dependencies

EXIT_OK = 0
EXIT_MISSING = 1
EXIT_BAD_CONFIG = 2


def run_check(config_path: Path, out: Callable[[str], None] = print) -> int:
    """Affiche l'état de la configuration et des dépendances ; renvoie le code de sortie."""
    config = _check_config(config_path, out)
    if config is None:
        return EXIT_BAD_CONFIG
    dependencies = required_dependencies(config)
    missing = find_missing(dependencies)
    out("Dépendances :")
    for dependency in dependencies:
        out(_dependency_line(dependency, dependency not in missing))
    if not missing:
        out("Tout est en place.")
        return EXIT_OK
    out("")
    out("Pour installer ce qui manque :")
    out("  " + " ".join(install_command(missing)))
    for hint in dict.fromkeys(dependency.hint for dependency in missing if dependency.hint):
        out("  " + hint)
    return EXIT_MISSING


def _check_config(config_path: Path, out: Callable[[str], None]) -> Config | None:
    try:
        config = load_config(config_path)
    except ConfigError as error:
        out(f"Configuration invalide : {error}")
        return None
    if config_path.exists():
        out(f"Configuration : {config_path}")
    else:
        out(f"Configuration : {config_path} absent, valeurs par défaut (créé par « setup »).")
    return config


def _dependency_line(dependency: Dependency, available: bool) -> str:
    mark = "✔" if available else "✘"
    line = f"  {mark} {dependency.name:<14} {dependency.purpose}"
    return line if available else f"{line} (paquet {dependency.package})"
