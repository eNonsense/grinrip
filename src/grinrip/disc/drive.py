"""The inserted disc: video DVD or not, device, volume name, ejection."""

import re
import subprocess
from collections.abc import Callable
from pathlib import Path

# Runs a command and returns (exit code, standard output).
Runner = Callable[[list[str]], tuple[int, str]]

MOUNTS_FILE = Path("/proc/self/mounts")
DEFAULT_NAME = "DVD"


def run_command(args: list[str]) -> tuple[int, str]:
    result = subprocess.run(args, capture_output=True, text=True, check=False)
    return result.returncode, result.stdout


def is_video_dvd(mount_point: Path) -> bool:
    """A video DVD has a VIDEO_TS folder at its root (case varies with the mount)."""
    try:
        return any(entry.is_dir() and entry.name.upper() == "VIDEO_TS" for entry in mount_point.iterdir())
    except OSError:
        return False


def find_device(mount_point: Path, mounts_file: Path = MOUNTS_FILE) -> str | None:
    """Return the device (for example /dev/sr0) mounted on this mount point."""
    target = str(mount_point.resolve())
    for line in mounts_file.read_text(encoding="utf-8").splitlines():
        fields = line.split()
        if len(fields) >= 2 and _unescape(fields[1]) == target:
            return _unescape(fields[0])
    return None


def _unescape(field: str) -> str:
    r"""Decode the escaped characters of /proc/mounts (\040 for a space…)."""
    return re.sub(r"\\([0-7]{3})", lambda match: chr(int(match.group(1), 8)), field)


def volume_label(device: str, run: Runner = run_command) -> str:
    """Label of the disc file system, or an empty string."""
    code, output = run(["lsblk", "--nodeps", "--noheadings", "--output", "LABEL", device])
    return output.strip() if code == 0 else ""


def file_name_from_label(label: str) -> str:
    """Turn the volume label into a safe file name.

    Spaces become "_" and only letters, digits, "-", "_" and "." are kept;
    an empty label gives "DVD".
    """
    name = re.sub(r"\s+", "_", label.strip())
    name = re.sub(r"[^\w.-]", "", name).strip("._-")
    return name or DEFAULT_NAME


def disc_name(mount_point: Path, device: str | None, run: Runner = run_command) -> str:
    """Volume name; otherwise, name of the mount point (often the label itself)."""
    label = volume_label(device, run) if device else ""
    return file_name_from_label(label or mount_point.name)


def eject(device: str, run: Runner = run_command) -> bool:
    """Eject the disc; return False on failure."""
    code, _ = run(["eject", device])
    return code == 0


class SystemDrive:
    """The real drive (Drive interface of services.py)."""

    def is_video_dvd(self, mount_point: Path) -> bool:
        return is_video_dvd(mount_point)

    def find_device(self, mount_point: Path) -> str | None:
        return find_device(mount_point)

    def disc_name(self, mount_point: Path, device: str | None) -> str:
        return disc_name(mount_point, device)

    def eject(self, device: str) -> bool:
        return eject(device)
