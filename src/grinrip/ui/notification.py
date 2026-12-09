"""Desktop notification that goes with the rip question, with "Rip" and "Ignore" buttons.

Under Wayland, no application can keep its window above the others: the rip
question may open behind another window. The notification shows that a DVD
waits for an answer, and answers without the window: its buttons answer, a
click on its body brings the window forward (with the activation token that
the server sends just before, without which Wayland may refuse to raise the
window). When the window is answered,
the notification is closed, and the other way round.

The notification server is reached over the session D-Bus
(org.freedesktop.Notifications) through a NotificationBus; the tests give
a fake one. Without a server, the window stays alone: it is not an error.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Protocol
from xml.sax.saxutils import escape

from grinrip.i18n import _

ACTION_RIP = "rip"
ACTION_IGNORE = "ignore"
ACTION_SHOW = "default"  # click on the body of the notification (standard name)
URGENCY_CRITICAL = 2  # stays on screen until answered, instead of going to the notification list


class NotificationError(Exception):
    """The notification server is missing or refuses the request."""


class NotificationBus(Protocol):
    def capabilities(self) -> list[str]: ...
    def notify(self, summary: str, body: str, icon: str, actions: list[str], urgency: int) -> int: ...
    def close(self, notification_id: int) -> None: ...
    def on_signal(self, handler: Callable[[str, tuple], None]) -> None: ...


class QuestionNotification:
    """Notification of the rip question; every failure leaves the window alone."""

    def __init__(self, bus_factory: Callable[[], NotificationBus]) -> None:
        self._bus_factory = bus_factory
        self._bus: NotificationBus | None = None
        self._id: int | None = None
        self._on_answer: Callable[[bool], None] = lambda rip: None
        self._on_show: Callable[[str | None], None] = lambda token: None
        self._token: str | None = None  # activation token of the last click

    def show(self, title: str, text: str, icon: Path,
             on_answer: Callable[[bool], None], on_show: Callable[[str | None], None]) -> None:
        """Send the notification; on_answer(True) for "Rip", (False) for "Ignore".

        on_show(token) on a click on the body: the activation token, or None.
        """
        self._on_answer, self._on_show = on_answer, on_show
        try:
            self._bus = self._bus_factory()
            capabilities = self._bus.capabilities()
            actions = ([ACTION_SHOW, "", ACTION_IGNORE, _("Ignore"), ACTION_RIP, _("Rip")]
                       if "actions" in capabilities else [])
            body = escape(text) if "body-markup" in capabilities else text
            self._bus.on_signal(self._signal)
            self._id = self._bus.notify(title, body, str(icon), actions, URGENCY_CRITICAL)
        except NotificationError:
            self._bus = self._id = None

    def close(self) -> None:
        """Remove the notification, if it is still there."""
        notification_id, self._id = self._id, None
        if self._bus is not None and notification_id is not None:
            try:
                self._bus.close(notification_id)
            except NotificationError:
                pass

    def _signal(self, name: str, arguments: tuple) -> None:
        if self._id is None or not arguments or arguments[0] != self._id:
            return
        if name == "NotificationClosed":
            self._id = None  # dismissed: the window stays, with its countdown
        elif name == "ActivationToken":
            self._token = arguments[1]
        elif name == "ActionInvoked" and arguments[1] == ACTION_SHOW:
            token, self._token = self._token, None
            self._on_show(token)
        elif name == "ActionInvoked" and arguments[1] in (ACTION_RIP, ACTION_IGNORE):
            self._id = None
            self._on_answer(arguments[1] == ACTION_RIP)


class SessionNotifications:
    """The real notification server (NotificationBus), through Gio."""

    BUS_NAME = PATH = "org.freedesktop.Notifications"
    TIMEOUT_MS = 2000

    def __init__(self) -> None:
        from gi.repository import Gio, GLib
        self._Gio, self._GLib = Gio, GLib
        try:
            self._proxy = Gio.DBusProxy.new_for_bus_sync(
                Gio.BusType.SESSION, Gio.DBusProxyFlags.NONE, None, self.BUS_NAME,
                "/org/freedesktop/Notifications", self.BUS_NAME, None)
        except GLib.Error as error:
            raise NotificationError(error.message) from error

    def capabilities(self) -> list[str]:
        return self._call("GetCapabilities", None)[0]

    def notify(self, summary: str, body: str, icon: str, actions: list[str], urgency: int) -> int:
        hints = {"urgency": self._GLib.Variant("y", urgency)}
        parameters = self._GLib.Variant("(susssasa{sv}i)", ("Grinrip", 0, icon, summary, body, actions, hints, 0))
        return self._call("Notify", parameters)[0]

    def close(self, notification_id: int) -> None:
        self._call("CloseNotification", self._GLib.Variant("(u)", (notification_id,)))

    def on_signal(self, handler: Callable[[str, tuple], None]) -> None:
        self._proxy.connect("g-signal", lambda _proxy, _sender, name, parameters: handler(name, parameters.unpack()))

    def _call(self, method: str, parameters: object) -> tuple:
        try:
            result = self._proxy.call_sync(method, parameters, self._Gio.DBusCallFlags.NONE, self.TIMEOUT_MS, None)
        except self._GLib.Error as error:
            raise NotificationError(error.message) from error
        return result.unpack()
