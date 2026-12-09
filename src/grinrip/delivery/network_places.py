"""Network disks known to the desktop, to prefill the network copy.

Sources: the locations mounted by GVFS and the GTK bookmarks (shared by the
file managers of GNOME, Cinnamon, MATE and Xfce), the places of KDE's Dolphin,
and the hosts of ~/.ssh/config (whose folder is left to fill in). Only
sftp:// (and ssh://) addresses are suitable: they are the ones the copy
commands can reach.
"""

import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass, replace
from pathlib import Path
from urllib.parse import unquote, urlsplit

from grinrip.delivery.ssh_hosts import DEFAULT_SSH_CONFIG, ssh_hosts
from grinrip.i18n import N_, _

SCHEMES = ("sftp", "ssh")
DEFAULT_BOOKMARKS = Path.home() / ".config" / "gtk-3.0" / "bookmarks"
DEFAULT_DOLPHIN_PLACES = Path.home() / ".local" / "share" / "user-places.xbel"

# Labels of the selector, by origin of the location.
BOOKMARKED = N_("Bookmark: {place}")
MOUNTED = N_("Mounted: {place}")
MOUNTED_AND_BOOKMARKED = N_("Mounted and bookmarked: {place}")
SSH_HOST = N_("SSH host: {place}")


@dataclass(frozen=True)
class NetworkPlace:
    label: str  # text shown in the selector
    host: str  # user@server, or server alone (name declared in ~/.ssh/config)
    remote_path: str  # empty for an SSH host: the folder is left to fill in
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
    """GTK bookmarks (one address per line, followed by an optional name)."""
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
    """Locations mounted by GVFS (the ones the GTK file managers show): [(name, address)]."""
    try:
        import gi

        gi.require_version("Gio", "2.0")
        from gi.repository import Gio
    except (ImportError, ValueError):
        return []
    return [(mount.get_name(), mount.get_root().get_uri()) for mount in Gio.VolumeMonitor.get().get_mounts()]


def dolphin_places(xbel: Path = DEFAULT_DOLPHIN_PLACES) -> list[NetworkPlace]:
    """Places of KDE's Dolphin (XBEL file: <bookmark href="…"><title>…</title></bookmark>)."""
    try:
        root = ElementTree.parse(xbel).getroot()
    except (OSError, ElementTree.ParseError):
        return []
    places = []
    for bookmark in root.iter("bookmark"):
        place = place_from_uri(bookmark.get("href", ""), BOOKMARKED, bookmark.findtext("title", "").strip())
        if place:
            places.append(place)
    return places


def ssh_host_places(config: Path = DEFAULT_SSH_CONFIG) -> list[NetworkPlace]:
    """Hosts of ~/.ssh/config, without a folder."""
    return [NetworkPlace(label=_(SSH_HOST).format(place=host), host=host, remote_path="")
            for host in ssh_hosts(config)]


def known_places(bookmarks: Path = DEFAULT_BOOKMARKS,
                 mounted: list[tuple[str, str]] | None = None,
                 dolphin: Path = DEFAULT_DOLPHIN_PLACES,
                 ssh_config: Path = DEFAULT_SSH_CONFIG) -> list[NetworkPlace]:
    """Mounted locations, bookmarks, then SSH hosts.

    A bookmark already mounted appears only once (MOUNTED_AND_BOOKMARKED); an
    SSH host already offered with a folder is not offered again without one.
    """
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
    for place in bookmarked_places(bookmarks) + dolphin_places(dolphin):
        key = (place.host, place.port, place.remote_path)
        if key in mounted_sources:
            uri, name = mounted_sources.pop(key)
            both = place_from_uri(uri, MOUNTED_AND_BOOKMARKED, name)
            places[key] = replace(places[key], label=both.label) if both else places[key]
        places.setdefault(key, place)
    hosts = {place.host for place in places.values()}
    for place in ssh_host_places(ssh_config):
        if place.host not in hosts:
            places[(place.host, None, "")] = place
    return list(places.values())
