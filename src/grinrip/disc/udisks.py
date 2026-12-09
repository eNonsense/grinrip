"""The optical discs seen through udisks, over the system D-Bus (Gio, from PyGObject).

udisks publishes one object per drive and one per block device; Gio keeps a
copy of their properties up to date, so reading them makes no D-Bus call.
optical_discs() turns these properties into OpticalDisc values: it needs no
bus and is tested on its own.
"""

import logging
import os
from collections.abc import Callable
from pathlib import Path

from gi.repository import Gio, GLib

from grinrip.disc.watcher import OpticalDisc

logger = logging.getLogger("grinrip.watcher")

BUS_NAME = "org.freedesktop.UDisks2"
ROOT_PATH = "/org/freedesktop/UDisks2"
BLOCK = "org.freedesktop.UDisks2.Block"
FILESYSTEM = "org.freedesktop.UDisks2.Filesystem"
DRIVE = "org.freedesktop.UDisks2.Drive"

# Object path → interface → property → unpacked value.
Objects = dict[str, dict[str, dict[str, object]]]


def optical_discs(objects: Objects) -> list[OpticalDisc]:
    """The block devices of the optical drives that hold a disc."""
    discs = []
    for path, interfaces in sorted(objects.items()):
        block = interfaces.get(BLOCK)
        if block is None:
            continue
        drive = objects.get(str(block.get("Drive", "/")), {}).get(DRIVE, {})
        if not (drive.get("Optical") and drive.get("MediaAvailable")):
            continue
        filesystem = interfaces.get(FILESYSTEM)
        mount_points = [_path(point) for point in filesystem.get("MountPoints", [])] if filesystem else []
        discs.append(OpticalDisc(key=path, device=str(_path(block.get("Device", []))),
                                 has_filesystem=filesystem is not None,
                                 mount_point=mount_points[0] if mount_points else None))
    return discs


def _path(value: object) -> Path:
    """A path in udisks ("ay": bytes ending with a null byte, unpacked as a list of numbers)."""
    return Path(os.fsdecode(bytes(value).rstrip(b"\0")))  # type: ignore[call-overload]


class Udisks:
    """The real udisks service (DiscMonitor interface of services.py)."""

    def __init__(self) -> None:
        """Connect to udisks; raises GLib.Error if it is unreachable."""
        self._manager = Gio.DBusObjectManagerClient.new_for_bus_sync(
            Gio.BusType.SYSTEM, Gio.DBusObjectManagerClientFlags.NONE, BUS_NAME, ROOT_PATH, None, None, None)

    def on_change(self, callback: Callable[[], None]) -> None:
        """Call callback after any change of object, interface or property."""
        for signal in ("object-added", "object-removed", "interface-added", "interface-removed",
                       "interface-proxy-properties-changed"):
            self._manager.connect(signal, lambda *_args: callback())

    def optical_discs(self) -> list[OpticalDisc]:
        return optical_discs(self._objects())

    def mount(self, key: str) -> None:
        """Ask udisks to mount the disc, without waiting: the result only goes to the log.

        No password is asked: if the system requires one, the mount fails.
        """
        proxy = self._manager.get_interface(key, FILESYSTEM)
        if proxy is None:
            return
        options = GLib.Variant("(a{sv})", ({"auth.no_user_interaction": GLib.Variant("b", True)},))
        proxy.call("Mount", options, Gio.DBusCallFlags.NONE, -1, None, _log_mount_result, key)

    def _objects(self) -> Objects:
        return {item.get_object_path(): {proxy.get_interface_name(): _properties(proxy)
                                         for proxy in item.get_interfaces()}
                for item in self._manager.get_objects()}


def _properties(proxy: Gio.DBusProxy) -> dict[str, object]:
    return {name: proxy.get_cached_property(name).unpack() for name in proxy.get_cached_property_names()}


def _log_mount_result(proxy: Gio.DBusProxy, result: Gio.AsyncResult, key: str) -> None:
    try:
        (mount_point,) = proxy.call_finish(result).unpack()
        logger.info("Mounted on %s.", mount_point)
    except GLib.Error as error:
        logger.warning("Cannot mount %s: %s", key, error.message)
