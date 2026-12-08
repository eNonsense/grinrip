"""Analyse d'un DVD que le lecteur peut recharger en pleine lecture.

Certains lecteurs « rechargent » un DVD protégé : le système le démonte puis le
remonte, et thunar-volman relance grinrip. Une analyse faite pendant ce temps
échoue ou s'arrête en route (titres manquants, film principal erroné) : elle est
écartée, et c'est le lancement suivant, après le remontage, qui fait le travail.
"""

from pathlib import Path

from grinrip.disc.scan import ScanError, ScanResult
from grinrip.services import Drive, HandBrake


class DiscVanished(Exception):
    """DVD démonté pendant l'analyse : son résultat n'est pas fiable."""


def scan_present_disc(mount_point: Path, handbrake: HandBrake, drive: Drive) -> ScanResult:
    """Analyse le DVD ; lève DiscVanished s'il a été démonté entre-temps (résultat tronqué ou échec)."""
    try:
        scan = handbrake.scan(mount_point)
    except ScanError as error:
        if not drive.is_video_dvd(mount_point):
            raise DiscVanished(str(error)) from error
        raise
    if not drive.is_video_dvd(mount_point):
        raise DiscVanished("analyse terminée sans le disque")
    return scan
