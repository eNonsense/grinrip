"""Reading of the command-line arguments and dispatch to the commands.

This is where the real implementations of the external tools are assembled
(real_services) and handed to the rip scenario.
"""

import argparse
import time
from pathlib import Path

from grinrip import __version__
from grinrip.config.settings import default_config_path
from grinrip.delivery.ssh_copy import SshCopy
from grinrip.disc.drive import SystemDrive
from grinrip.disc.dvd_read import LibDvdRead
from grinrip.disc.report import run_scan
from grinrip.disc.watch import run_watch as watch_command
from grinrip.encoding.handbrake import HandBrakeCli
from grinrip.encoding.mux import MkvMerge
from grinrip.i18n import _
from grinrip.rip import run_rip as rip_command
from grinrip.services import Services
from grinrip.system.check import run_check as check_command
from grinrip.system.install import run_setup as setup_command
from grinrip.system.file_manager import DesktopFileManager
from grinrip.system.install import run_undo as undo_command
from grinrip.tracks.tmdb import Tmdb
from grinrip.ui.config_window import run_config_editor
from grinrip.ui.demo import run_demo
from grinrip.ui.interaction import GtkInterface


def real_services() -> Services:
    """The real tools: GTK windows, drive, HandBrakeCLI, libdvdread, mkvmerge, ssh, file manager of the desktop,
    TMDb, system clock."""
    return Services(ui=GtkInterface(), drive=SystemDrive(), handbrake=HandBrakeCli(), dvd=LibDvdRead(),
                    muxer=MkvMerge(), network_copy=SshCopy(), file_manager=DesktopFileManager(), movie_database=Tmdb(),
                    clock=time.time)


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser with its subcommands."""
    parser = argparse.ArgumentParser(
        prog="grinrip",
        description=_("Automatic ripping of video DVDs with HandBrakeCLI."),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--config",
        type=Path,
        default=default_config_path(),
        help=_("configuration file (default: ~/.grinrip_config)"),
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar=_("command"))

    commands.add_parser("check", help=_("check the dependencies"))
    commands.add_parser("config", help=_("edit the configuration in a window"))

    setup = commands.add_parser("setup", help=_("install and configure grinrip"))
    setup.add_argument(
        "--undo",
        action="store_true",
        help=_("remove the menu entry and restore the thunar-volman configuration from before the installation"),
    )

    rip = commands.add_parser("rip", help=_("rip the mounted DVD"))
    rip.add_argument("mount_point", type=Path, help=_("mount point of the DVD"))
    rip.add_argument("--extrait", type=int, metavar=_("SECONDS"),
                     help=_("encode only the beginning of each title (for testing)"))

    commands.add_parser("watch", help=_("start the rip when a video DVD is inserted (run by the user service)"))

    scan = commands.add_parser("scan", help=_("scan the DVD and show its tracks (diagnosis)"))
    scan.add_argument("mount_point", type=Path, help=_("mount point of the DVD"))

    # Test command, not listed in the help: shows each dialog box.
    demo = commands.add_parser("demo-ui")
    demo.add_argument("--timeout", type=int, default=30, help=_("timeout of the rip question, in seconds"))

    return parser


def run_check(args: argparse.Namespace) -> int:
    return check_command(args.config)


def run_config(args: argparse.Namespace) -> int:
    return run_config_editor(args.config)


def run_setup(args: argparse.Namespace) -> int:
    return undo_command() if args.undo else setup_command(args.config)


def run_rip(args: argparse.Namespace) -> int:
    return rip_command(args.mount_point, args.config, real_services(), args.extrait)


def run_watch(args: argparse.Namespace) -> int:
    return watch_command(args.config)


def run_scan_report(args: argparse.Namespace) -> int:
    return run_scan(args.mount_point, args.config)


def run_demo_ui(args: argparse.Namespace) -> int:
    return run_demo(args.timeout)


COMMANDS = {
    "check": run_check,
    "config": run_config,
    "setup": run_setup,
    "rip": run_rip,
    "watch": run_watch,
    "scan": run_scan_report,
    "demo-ui": run_demo_ui,
}


def main(argv: list[str] | None = None) -> int:
    """Parse the arguments and run the requested command; return the exit code."""
    args = build_parser().parse_args(argv)
    return COMMANDS[args.command](args)
