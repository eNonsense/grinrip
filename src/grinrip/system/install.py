"""Setup command: configuration, dependencies, destination folder, menu.

Since step 24, the launch on insertion of a DVD comes from the user service
(watch command, tools/install-user-service.sh), no longer from thunar-volman:
setup no longer configures it, and setup --undo restores the thunar-volman
settings of a former installation.
"""

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from grinrip.config.settings import ConfigError, ensure_config_file, load_config
from grinrip.i18n import _
from grinrip.system import volman
from grinrip.system.deps import find_missing, install_command, required_dependencies
from grinrip.system.desktop import ENTRY_POINT, install_menu_entry, remove_menu_entry
from grinrip.system.xfconf import Xfconf, XfconfError

SERVICE_INSTALLER = ENTRY_POINT.parents[1] / "tools" / "install-user-service.sh"

EXIT_OK = 0
EXIT_INCOMPLETE = 1
EXIT_BAD_CONFIG = 2

Output = Callable[[str], None]


def ask_yes_no(question: str) -> bool:
    """Ask a question in the terminal; the default answer is no."""
    if not sys.stdin.isatty():
        print(_("{question} Cannot answer here (no interactive terminal):").format(question=question))
        print(_("run the command yourself in a terminal, then run setup again."))
        return False
    try:
        return input(_("{question} [y/N] ").format(question=question)).strip().lower() in ("o", "oui", "y", "yes")
    except EOFError:
        return False


def run_setup(
    config_path: Path,
    out: Output = print,
    ask: Callable[[str], bool] = ask_yes_no,
    run: Callable[[list[str]], int] = subprocess.call,
    home: Path | None = None,
) -> int:
    """Install grinrip step by step; stop at the first step that fails."""
    if ensure_config_file(config_path):
        out(_("Configuration created: {path}").format(path=config_path))
    else:
        out(_("Existing configuration kept: {path}").format(path=config_path))
    try:
        config = load_config(config_path)
    except ConfigError as error:
        out(_("Invalid configuration: {error}").format(error=error))
        return EXIT_BAD_CONFIG

    if not _install_dependencies(required_dependencies(config), out, ask, run):
        return EXIT_INCOMPLETE

    config.destination.mkdir(parents=True, exist_ok=True)
    out(_("Destination folder: {path}").format(path=config.destination))
    entry = install_menu_entry(config_path, home)
    out(_("Applications menu: \"Grinrip – Configuration\" ({path})").format(path=entry))
    out(_("Installation finished. To start grinrip when a video DVD is inserted, install the user service: {command}")
        .format(command=SERVICE_INSTALLER))
    return EXIT_OK


def run_undo(xfconf: Xfconf | None = None, backup_path: Path | None = None, out: Output = print,
             home: Path | None = None) -> int:
    """Remove the menu entry and restore the automatic launch from before the installation."""
    if remove_menu_entry(home):
        out(_("Entry \"Grinrip – Configuration\" removed from the applications menu."))
    try:
        restored = volman.restore(xfconf or Xfconf(), backup_path or volman.default_backup_path())
    except XfconfError as error:
        out(_("Cannot restore: {error}.").format(error=error))
        return EXIT_INCOMPLETE
    out(_("Original automatic launch settings restored.") if restored
        else _("No backup: nothing to restore."))
    return EXIT_OK


def _install_dependencies(dependencies, out: Output, ask, run) -> bool:
    missing = find_missing(dependencies)
    if not missing:
        out(_("Dependencies: everything is in place."))
        return True
    out(_("Missing dependencies: {names}").format(names=", ".join(d.name for d in missing)))
    command = install_command(missing)
    out("  " + " ".join(command))
    if not ask(_("Run this command now?")) or run(command) != 0:
        out(_("Dependencies not installed; run setup again afterwards."))
        return False
    still_missing = find_missing(dependencies)
    for dependency in still_missing:
        if dependency.hint:
            out(_("Still missing: {name} ({hint})").format(name=dependency.name, hint=_(dependency.hint)))
        else:
            out(_("Still missing: {name}").format(name=dependency.name))
    return not still_missing

