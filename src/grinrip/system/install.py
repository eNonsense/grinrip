"""Setup command: configuration, dependencies, automatic launch, destination folder, menu."""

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
    xfconf: Xfconf | None = None,
    backup_path: Path | None = None,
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

    try:
        _configure_volman(xfconf or Xfconf(), backup_path or volman.default_backup_path(), out)
    except XfconfError as error:
        out(_("Cannot set up the automatic launch: {error}.").format(error=error))
        out(_("The setup command must be run from the Xfce session."))
        return EXIT_INCOMPLETE

    config.destination.mkdir(parents=True, exist_ok=True)
    out(_("Destination folder: {path}").format(path=config.destination))
    entry = install_menu_entry(config_path, home)
    out(_("Applications menu: \"Grinrip – Configuration\" ({path})").format(path=entry))
    out(_("Installation finished: grinrip will start when a video DVD is inserted."))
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


def _configure_volman(xfconf: Xfconf, backup_path: Path, out: Output) -> None:
    settings = volman.wanted_settings(ENTRY_POINT)
    if volman.is_configured(xfconf, settings):
        out(_("Automatic launch: already configured."))
        return
    previous = xfconf.get("thunar-volman", "/autoplay-video-cds/command")
    volman.apply(xfconf, settings, backup_path)
    out(_("Automatic launch configured: {command}").format(command=volman.rip_command(ENTRY_POINT)))
    if previous:
        out("  " + _("(previous command saved: {command}; \"setup --undo\" to restore it)").format(command=previous))
