"""Network disks known to Thunar: bookmarks and mounted locations, to prefill the network copy.

Only sftp:// (and ssh://) addresses are suitable: they are the ones the copy
commands can reach.
"""

from dataclasses import dataclass, replace
from pathlib import Path
from urllib.parse import unquote, urlsplit

from grinrip.i18n import N_, _

SCHEMES = ("sftp", "ssh")
DEFAULT_BOOKMARKS = Path.home() / ".config" / "gtk-3.0" / "bookmarks"

# Labels of the selector, by origin of the location.
BOOKMARKED = N_("Bookmark: {place}")
MOUNTED = N_("Mounted: {place}")
MOUNTED_AND_BOOKMARKED = N_("Mounted and bookmarked: {place}")


@dataclass(frozen=True)
class NetworkPlace:
    label: str  # text shown in the selector
    host: str  # user@server, or server alone (name declared in ~/.ssh/config)
    remote_path: str
    port: int | None = None  # the one from the address; None if it gives none


def place_from_uri(uri: str, origin: str, name: str = "") -> NetworkPlace | None:
    """Location matching an address, or None if it is not suitable for the copy.

    `origin`: label template (BOOKMARKED, MOUNTED or MOUNTED_AND_BOOKMARKED).
    """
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
    return NetworkPlace(label=_(origin).format(place=shown), host=host, remote_path=path, port=port)


def bookmarked_places(bookmarks: Path = DEFAULT_BOOKMARKS) -> list[NetworkPlace]:
    """Thunar bookmarks (GTK bookmarks file: one address per line, followed by an optional name)."""
    try:
        lines = bookmarks.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    places = []
    for line in lines:
        uri, _separator, name = line.strip().partition(" ")
        place = place_from_uri(uri, BOOKMARKED, name.strip())
        if place:
            places.append(place)
    return places


def mounted_uris() -> list[tuple[str, str]]:
    """Locations mounted by GVFS (the ones Thunar shows): [(name, address)]."""
    try:
        import gi

        gi.require_version("Gio", "2.0")
        from gi.repository import Gio
    except (ImportError, ValueError):
        return []
    return [(mount.get_name(), mount.get_root().get_uri()) for mount in Gio.VolumeMonitor.get().get_mounts()]


def known_places(bookmarks: Path = DEFAULT_BOOKMARKS,
                 mounted: list[tuple[str, str]] | None = None) -> list[NetworkPlace]:
    """Mounted locations then bookmarks; a bookmark already mounted appears only once (MOUNTED_AND_BOOKMARKED)."""
    mounted = mounted_uris() if mounted is None else mounted
    places = {}
    mounted_sources = {}  # key → (address, name) of the mounted locations
    for name, uri in mounted:
        place = place_from_uri(uri, MOUNTED, name)
        if place:
            key = (place.host, place.port, place.remote_path)
            if key not in places:
                places[key] = place
                mounted_sources[key] = (uri, name)
    for place in bookmarked_places(bookmarks):
        key = (place.host, place.port, place.remote_path)
        if key in mounted_sources:
            uri, name = mounted_sources.pop(key)
            both = place_from_uri(uri, MOUNTED_AND_BOOKMARKED, name)
            places[key] = replace(places[key], label=both.label) if both else places[key]
        places.setdefault(key, place)
    return list(places.values())
