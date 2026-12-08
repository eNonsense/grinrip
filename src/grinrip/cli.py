"""Lecture des arguments de la ligne de commande et aiguillage vers les commandes.

C'est ici que les implémentations réelles des outils extérieurs sont assemblées
(real_services) et transmises au scénario du rip.
"""

import argparse
import time
from pathlib import Path

from grinrip import __version__
from grinrip.config.settings import default_config_path
from grinrip.delivery.ssh_copy import SshCopy
from grinrip.disc.drive import SystemDrive
from grinrip.disc.report import run_scan
from grinrip.encoding.handbrake import HandBrakeCli
from grinrip.rip import run_rip as rip_command
from grinrip.services import Services
from grinrip.system.check import run_check as check_command
from grinrip.system.install import run_setup as setup_command
from grinrip.system.file_manager import Thunar
from grinrip.system.install import run_undo as undo_command
from grinrip.tracks.tmdb import Tmdb
from grinrip.ui.config_window import run_config_editor
from grinrip.ui.demo import run_demo
from grinrip.ui.interaction import GtkInterface


def real_services() -> Services:
    """Les outils réels : fenêtres GTK, lecteur, HandBrakeCLI, ssh, Thunar, TMDb, horloge du système."""
    return Services(ui=GtkInterface(), drive=SystemDrive(), handbrake=HandBrakeCli(), network_copy=SshCopy(),
                    file_manager=Thunar(), movie_database=Tmdb(), clock=time.time)


def build_parser() -> argparse.ArgumentParser:
    """Construit l'analyseur d'arguments avec ses sous-commandes."""
    parser = argparse.ArgumentParser(
        prog="grinrip",
        description="Rip automatique de DVD vidéo avec HandBrakeCLI.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--config",
        type=Path,
        default=default_config_path(),
        help="fichier de configuration (par défaut : ~/.grinrip_config)",
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="commande")

    commands.add_parser("check", help="vérifier les dépendances")
    commands.add_parser("config", help="modifier la configuration dans une fenêtre")

    setup = commands.add_parser("setup", help="installer et configurer grinrip")
    setup.add_argument(
        "--undo",
        action="store_true",
        help="retirer l'entrée de menu et restaurer la configuration de thunar-volman d'avant l'installation",
    )

    rip = commands.add_parser("rip", help="ripper le DVD monté")
    rip.add_argument("mount_point", type=Path, help="point de montage du DVD")
    rip.add_argument("--extrait", type=int, metavar="SECONDES",
                     help="n'encoder que le début de chaque titre (pour tester)")

    scan = commands.add_parser("scan", help="analyser le DVD et afficher ses pistes (diagnostic)")
    scan.add_argument("mount_point", type=Path, help="point de montage du DVD")

    # Commande de test, absente de l'aide : affiche chaque boîte de dialogue.
    demo = commands.add_parser("demo-ui")
    demo.add_argument("--timeout", type=int, default=30, help="délai de la question, en secondes")

    return parser


def run_check(args: argparse.Namespace) -> int:
    return check_command(args.config)


def run_config(args: argparse.Namespace) -> int:
    return run_config_editor(args.config)


def run_setup(args: argparse.Namespace) -> int:
    return undo_command() if args.undo else setup_command(args.config)


def run_rip(args: argparse.Namespace) -> int:
    return rip_command(args.mount_point, args.config, real_services(), args.extrait)


def run_scan_report(args: argparse.Namespace) -> int:
    return run_scan(args.mount_point, args.config)


def run_demo_ui(args: argparse.Namespace) -> int:
    return run_demo(args.timeout)


COMMANDS = {
    "check": run_check,
    "config": run_config,
    "setup": run_setup,
    "rip": run_rip,
    "scan": run_scan_report,
    "demo-ui": run_demo_ui,
}


def main(argv: list[str] | None = None) -> int:
    """Analyse les arguments et exécute la commande demandée ; renvoie le code de sortie."""
    args = build_parser().parse_args(argv)
    return COMMANDS[args.command](args)
