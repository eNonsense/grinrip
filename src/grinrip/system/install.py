"""Commande setup : configuration, dépendances, lancement automatique, dossier de destination, menu."""

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from grinrip.config.settings import ConfigError, ensure_config_file, load_config
from grinrip.system import volman
from grinrip.system.deps import find_missing, install_command, required_dependencies
from grinrip.system.desktop import ENTRY_POINT, install_menu_entry, remove_menu_entry
from grinrip.system.xfconf import Xfconf, XfconfError

EXIT_OK = 0
EXIT_INCOMPLETE = 1
EXIT_BAD_CONFIG = 2

Output = Callable[[str], None]


def ask_yes_no(question: str) -> bool:
    """Pose une question dans le terminal ; la réponse par défaut est non."""
    if not sys.stdin.isatty():
        print(f"{question} Impossible de répondre ici (pas de terminal interactif) :")
        print("lancer la commande vous-même dans un terminal, puis relancer setup.")
        return False
    try:
        return input(f"{question} [o/N] ").strip().lower() in ("o", "oui", "y", "yes")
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
    """Installe grinrip pas à pas ; s'arrête à la première étape qui échoue."""
    if ensure_config_file(config_path):
        out(f"Configuration créée : {config_path}")
    else:
        out(f"Configuration existante conservée : {config_path}")
    try:
        config = load_config(config_path)
    except ConfigError as error:
        out(f"Configuration invalide : {error}")
        return EXIT_BAD_CONFIG

    if not _install_dependencies(required_dependencies(config), out, ask, run):
        return EXIT_INCOMPLETE

    try:
        _configure_volman(xfconf or Xfconf(), backup_path or volman.default_backup_path(), out)
    except XfconfError as error:
        out(f"Réglage du lancement automatique impossible : {error}.")
        out("La commande setup doit être lancée depuis la session Xfce.")
        return EXIT_INCOMPLETE

    config.destination.mkdir(parents=True, exist_ok=True)
    out(f"Dossier de destination : {config.destination}")
    entry = install_menu_entry(config_path, home)
    out(f"Menu des applications : « Grinrip – Configuration » ({entry})")
    out("Installation terminée : grinrip se lancera à l'insertion d'un DVD vidéo.")
    return EXIT_OK


def run_undo(xfconf: Xfconf | None = None, backup_path: Path | None = None, out: Output = print,
             home: Path | None = None) -> int:
    """Retire l'entrée de menu et restaure le lancement automatique d'avant l'installation."""
    if remove_menu_entry(home):
        out("Entrée « Grinrip – Configuration » retirée du menu des applications.")
    try:
        restored = volman.restore(xfconf or Xfconf(), backup_path or volman.default_backup_path())
    except XfconfError as error:
        out(f"Restauration impossible : {error}.")
        return EXIT_INCOMPLETE
    out("Réglages d'origine du lancement automatique restaurés." if restored
        else "Aucune sauvegarde : rien à restaurer.")
    return EXIT_OK


def _install_dependencies(dependencies, out: Output, ask, run) -> bool:
    missing = find_missing(dependencies)
    if not missing:
        out("Dépendances : tout est en place.")
        return True
    out("Dépendances manquantes : " + ", ".join(d.name for d in missing))
    command = install_command(missing)
    out("  " + " ".join(command))
    if not ask("Lancer cette commande maintenant ?") or run(command) != 0:
        out("Installation des dépendances non faite ; relancer setup ensuite.")
        return False
    still_missing = find_missing(dependencies)
    for dependency in still_missing:
        out(f"Toujours manquant : {dependency.name}" + (f" ({dependency.hint})" if dependency.hint else ""))
    return not still_missing


def _configure_volman(xfconf: Xfconf, backup_path: Path, out: Output) -> None:
    settings = volman.wanted_settings(ENTRY_POINT)
    if volman.is_configured(xfconf, settings):
        out("Lancement automatique : déjà configuré.")
        return
    previous = xfconf.get("thunar-volman", "/autoplay-video-cds/command")
    volman.apply(xfconf, settings, backup_path)
    out(f"Lancement automatique configuré : {volman.rip_command(ENTRY_POINT)}")
    if previous:
        out(f"  (commande précédente sauvegardée : {previous} ; « setup --undo » pour la restaurer)")
