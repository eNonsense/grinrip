"""Le disque inséré : DVD vidéo ou non, périphérique, nom du volume, éjection."""

import re
import subprocess
from collections.abc import Callable
from pathlib import Path

# Exécute une commande et renvoie (code de sortie, sortie standard).
Runner = Callable[[list[str]], tuple[int, str]]

MOUNTS_FILE = Path("/proc/self/mounts")
DEFAULT_NAME = "DVD"


def run_command(args: list[str]) -> tuple[int, str]:
    result = subprocess.run(args, capture_output=True, text=True, check=False)
    return result.returncode, result.stdout


def is_video_dvd(mount_point: Path) -> bool:
    """Un DVD vidéo contient un dossier VIDEO_TS à sa racine (casse variable selon le montage)."""
    try:
        return any(entry.is_dir() and entry.name.upper() == "VIDEO_TS" for entry in mount_point.iterdir())
    except OSError:
        return False


def find_device(mount_point: Path, mounts_file: Path = MOUNTS_FILE) -> str | None:
    """Renvoie le périphérique (par exemple /dev/sr0) monté sur ce point de montage."""
    target = str(mount_point.resolve())
    for line in mounts_file.read_text(encoding="utf-8").splitlines():
        fields = line.split()
        if len(fields) >= 2 and _unescape(fields[1]) == target:
            return _unescape(fields[0])
    return None


def _unescape(field: str) -> str:
    r"""Décode les caractères échappés de /proc/mounts (\040 pour une espace…)."""
    return re.sub(r"\\([0-7]{3})", lambda match: chr(int(match.group(1), 8)), field)


def volume_label(device: str, run: Runner = run_command) -> str:
    """Étiquette du système de fichiers du disque, ou chaîne vide."""
    code, output = run(["lsblk", "--nodeps", "--noheadings", "--output", "LABEL", device])
    return output.strip() if code == 0 else ""


def file_name_from_label(label: str) -> str:
    """Transforme l'étiquette du volume en nom de fichier sûr.

    Les espaces deviennent des « _ » et seuls les lettres, chiffres, « - », « _ »
    et « . » sont gardés ; une étiquette vide donne « DVD ».
    """
    name = re.sub(r"\s+", "_", label.strip())
    name = re.sub(r"[^\w.-]", "", name).strip("._-")
    return name or DEFAULT_NAME


def disc_name(mount_point: Path, device: str | None, run: Runner = run_command) -> str:
    """Nom du volume ; à défaut, nom du point de montage (souvent l'étiquette elle-même)."""
    label = volume_label(device, run) if device else ""
    return file_name_from_label(label or mount_point.name)


def eject(device: str, run: Runner = run_command) -> bool:
    """Éjecte le disque ; renvoie False en cas d'échec."""
    code, _ = run(["eject", device])
    return code == 0


class SystemDrive:
    """Le lecteur réel (interface Drive de services.py)."""

    def is_video_dvd(self, mount_point: Path) -> bool:
        return is_video_dvd(mount_point)

    def find_device(self, mount_point: Path) -> str | None:
        return find_device(mount_point)

    def disc_name(self, mount_point: Path, device: str | None) -> str:
        return disc_name(mount_point, device)

    def eject(self, device: str) -> bool:
        return eject(device)
