"""Check command: checks the configuration and the dependencies, and prints the result."""

from collections.abc import Callable
from pathlib import Path

from grinrip.config.settings import Config, ConfigError, load_config
from grinrip.i18n import _
from grinrip.system.deps import Dependency, find_missing, install_command, required_dependencies

EXIT_OK = 0
EXIT_MISSING = 1
EXIT_BAD_CONFIG = 2


def run_check(config_path: Path, out: Callable[[str], None] = print) -> int:
    """Print the state of the configuration and the dependencies; return the exit code."""
    config = _check_config(config_path, out)
    if config is None:
        return EXIT_BAD_CONFIG
    dependencies = required_dependencies(config)
    missing = find_missing(dependencies)
    out(_("Dependencies:"))
    for dependency in dependencies:
        out(_dependency_line(dependency, dependency not in missing))
    if not missing:
        out(_("Everything is in place."))
        return EXIT_OK
    out("")
    out(_("To install what is missing:"))
    out("  " + " ".join(install_command(missing)))
    for hint in dict.fromkeys(dependency.hint for dependency in missing if dependency.hint):
        out("  " + _(hint))
    return EXIT_MISSING


def _check_config(config_path: Path, out: Callable[[str], None]) -> Config | None:
    try:
        config = load_config(config_path)
    except ConfigError as error:
        out(_("Invalid configuration: {error}").format(error=error))
        return None
    if config_path.exists():
        out(_("Configuration: {path}").format(path=config_path))
    else:
        out(_("Configuration: {path} missing, default values (created by \"setup\").").format(path=config_path))
    return config


def _dependency_line(dependency: Dependency, available: bool) -> str:
    mark = "✔" if available else "✘"
    line = f"  {mark} {dependency.name:<14} {_(dependency.purpose)}"
    return line if available else _("{line} (package {package})").format(line=line, package=dependency.package)
