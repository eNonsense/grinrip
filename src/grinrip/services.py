"""Les outils extérieurs du scénario du rip, décrits par des interfaces.

rip.py et les modules qu'il appelle ne connaissent que ces interfaces : cli.py
leur donne les implémentations réelles (HandBrakeCLI, GTK, ssh…), les tests des
implémentations factices. Changer d'outil ou de bibliothèque graphique ne touche
donc que son implémentation.
"""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from grinrip.config.settings import TransferSettings
from grinrip.disc.scan import ScanResult
from grinrip.encoding.encode import ProgressCallback
from grinrip.tracks.subtitles import ForcedTrack
from grinrip.tracks.tmdb import TmdbMatch

# Avancement de 0 à 100 (recherche) ou de 0 à 1 (copie) → False pour interrompre.
StepProgress = Callable[[float], bool]


class Progress(Protocol):
    """Fenêtre de progression, à utiliser avec « with »."""

    @property
    def cancelled(self) -> bool: ...
    def update(self, percent: float, text: str | None = None) -> None: ...
    def pause_estimate(self, text: str) -> None: ...
    def resume_estimate(self) -> None: ...
    def __enter__(self) -> "Progress": ...
    def __exit__(self, *exc_info: object) -> None: ...


class UserInterface(Protocol):
    """Les fenêtres du rip : question, erreur, progression."""

    def ask_rip(self, disc_name: str, timeout: int, episodes: int) -> bool: ...
    def show_error(self, message: str, config_path: Path | None = None) -> None: ...
    def progress(self, text: str) -> Progress: ...


class Drive(Protocol):
    """Le lecteur et le disque inséré."""

    def is_video_dvd(self, mount_point: Path) -> bool: ...
    def find_device(self, mount_point: Path) -> str | None: ...
    def disc_name(self, mount_point: Path, device: str | None) -> str: ...
    def eject(self, device: str) -> bool: ...


class HandBrake(Protocol):
    """HandBrakeCLI : analyse, preset, recherche des sous-titres forcés, encodage."""

    def scan(self, mount_point: Path) -> ScanResult: ...
    def prepare_preset(self, preset: str, path: Path) -> list[str]: ...
    def search_forced(self, command: list[str], output: Path, log_path: Path,
                      on_progress: StepProgress) -> ForcedTrack | None: ...
    def encode(self, command_for: Callable[[Path], list[str]], final_path: Path,
               on_progress: ProgressCallback, log_path: Path) -> None: ...


class NetworkCopy(Protocol):
    """Copie vers le disque réseau (rsync, scp ou sftp)."""

    def check(self, settings: TransferSettings) -> None: ...
    def copy(self, settings: TransferSettings, local: Path, on_progress: StepProgress, log_path: Path) -> None: ...


class FileManager(Protocol):
    """Gestionnaire de fichiers du bureau ; lève OSError s'il ne peut pas être lancé."""

    def open_folder(self, location: str) -> None: ...


class MovieDatabase(Protocol):
    """Base de films (TMDb) : langue d'origine d'un film ou d'une série."""

    def find_original_language(self, disc_name: str, api_key: str,
                               disc_languages: list[str]) -> TmdbMatch | None: ...


Clock = Callable[[], float]  # heure actuelle, en secondes (time.time)


@dataclass(frozen=True)
class Services:
    """Tous les outils extérieurs du rip, réunis pour être transmis d'un bloc."""

    ui: UserInterface
    drive: Drive
    handbrake: HandBrake
    network_copy: NetworkCopy
    file_manager: FileManager
    movie_database: MovieDatabase
    clock: Clock
