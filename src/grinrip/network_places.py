"""Disques réseau connus de Thunar : favoris et emplacements montés, pour préremplir la copie réseau.

Seules les adresses sftp:// (et ssh://) conviennent : ce sont celles que les
commandes de copie savent joindre.
"""

from dataclasses import dataclass, replace
from pathlib import Path
from urllib.parse import unquote, urlsplit

SCHEMES = ("sftp", "ssh")
DEFAULT_BOOKMARKS = Path.home() / ".config" / "gtk-3.0" / "bookmarks"


@dataclass(frozen=True)
class NetworkPlace:
    label: str  # texte affiché dans le sélecteur
    host: str  # utilisateur@serveur, ou serveur seul (nom déclaré dans ~/.ssh/config)
    remote_path: str
    port: int | None = None  # celui de l'adresse ; None si elle n'en donne pas


def place_from_uri(uri: str, origin: str, name: str = "") -> NetworkPlace | None:
    """Emplacement correspondant à une adresse, ou None si elle ne convient pas à la copie."""
    try:
        parts = urlsplit(uri.strip())
        port = parts.port
    except ValueError:
        return None
    if parts.scheme not in SCHEMES or not parts.hostname:
        return None
    host = f"{unquote(parts.username)}@{parts.hostname}" if parts.username else parts.hostname
    path = unquote(parts.path) or "/"
    if len(path) > 1:
        path = path.rstrip("/")
    where = f"{host}:{port}:{path}" if port else f"{host}:{path}"
    shown = f"{name} — {where}" if name and name != host else where
    return NetworkPlace(label=f"{origin} : {shown}", host=host, remote_path=path, port=port)


def bookmarked_places(bookmarks: Path = DEFAULT_BOOKMARKS) -> list[NetworkPlace]:
    """Favoris de Thunar (fichier des signets GTK : une adresse par ligne, suivie d'un nom facultatif)."""
    try:
        lines = bookmarks.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    places = []
    for line in lines:
        uri, _, name = line.strip().partition(" ")
        place = place_from_uri(uri, "Favori", name.strip())
        if place:
            places.append(place)
    return places


def mounted_uris() -> list[tuple[str, str]]:
    """Emplacements montés par GVFS (ceux que Thunar affiche) : [(nom, adresse)]."""
    try:
        import gi

        gi.require_version("Gio", "2.0")
        from gi.repository import Gio
    except (ImportError, ValueError):
        return []
    return [(mount.get_name(), mount.get_root().get_uri()) for mount in Gio.VolumeMonitor.get().get_mounts()]


def known_places(bookmarks: Path = DEFAULT_BOOKMARKS,
                 mounted: list[tuple[str, str]] | None = None) -> list[NetworkPlace]:
    """Emplacements montés puis favoris ; un favori déjà monté n'apparaît qu'une fois (« Monté et favori »)."""
    mounted = mounted_uris() if mounted is None else mounted
    places = {}
    for place in [place_from_uri(uri, "Monté", name) for name, uri in mounted]:
        if place:
            places.setdefault((place.host, place.port, place.remote_path), place)
    for place in bookmarked_places(bookmarks):
        key = (place.host, place.port, place.remote_path)
        if key in places and places[key].label.startswith("Monté :"):
            places[key] = replace(places[key], label=places[key].label.replace("Monté :", "Monté et favori :", 1))
        places.setdefault(key, place)
    return list(places.values())
