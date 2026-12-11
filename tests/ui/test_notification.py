"""Tests of the notification of the rip question (notification.py), with a fake notification server."""

import unittest
from collections.abc import Callable
from pathlib import Path

from grinrip.ui.notification import NotificationError, QuestionNotification, is_wanted

ICON = Path("/usr/share/grinrip/grinrip.svg")


class FakeNotificationServer:
    """Records the notifications; `emit` plays a signal of the server."""

    def __init__(self, capabilities: tuple[str, ...] = ("actions", "body", "body-markup"),
                 name: str = "gnome-shell") -> None:
        self._capabilities = list(capabilities)
        self._name = name
        self.sent: list[dict] = []
        self.closed: list[int] = []
        self.handlers: list[Callable[[str, tuple], None]] = []
        self.fail_on: str | None = None

    def _check(self, method: str) -> None:
        if self.fail_on == method:
            raise NotificationError("org.freedesktop.DBus.Error.ServiceUnknown")

    def capabilities(self) -> list[str]:
        self._check("capabilities")
        return self._capabilities

    def server_name(self) -> str:
        self._check("server_name")
        return self._name

    def notify(self, summary: str, body: str, icon: str, actions: list[str], urgency: int) -> int:
        self._check("notify")
        self.sent.append({"summary": summary, "body": body, "icon": icon, "actions": actions, "urgency": urgency})
        return 7

    def close(self, notification_id: int) -> None:
        self._check("close")
        self.closed.append(notification_id)

    def on_signal(self, handler: Callable[[str, tuple], None]) -> None:
        self.handlers.append(handler)

    def emit(self, name: str, *arguments: object) -> None:
        for handler in self.handlers:
            handler(name, arguments)


class WantedTest(unittest.TestCase):
    def test_only_under_wayland(self) -> None:
        """Under X11 the window stays above the others: no notification."""
        self.assertTrue(is_wanted("GdkWaylandDisplay"))
        self.assertFalse(is_wanted("GdkX11Display"))
        self.assertFalse(is_wanted("GdkWaylandDisplay", {"GRINRIP_NOTIFICATION": "off"}))  # VM tests
        self.assertTrue(is_wanted("GdkWaylandDisplay", {"GRINRIP_NOTIFICATION": "on"}))


class QuestionNotificationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.server = FakeNotificationServer()
        self.answers: list[bool] = []
        self.shown: list[str | None] = []
        self.notification = QuestionNotification(lambda: self.server)

    def show(self) -> None:
        self.notification.show("Grinrip", "A video DVD was inserted: FILM & co", ICON, self.answers.append,
                               self.shown.append)

    def test_sent_with_rip_and_ignore_buttons(self) -> None:
        self.show()
        self.assertEqual(self.server.sent, [{
            "summary": "Grinrip", "body": "A video DVD was inserted: FILM &amp; co", "icon": str(ICON),
            "actions": ["default", "", "ignore", "Ignore", "rip", "Rip"], "urgency": 2}])

    def test_xfce_server_without_body_action(self) -> None:
        """xfce4-notifyd sends the body action instead of the button clicked: it is left out."""
        self.server = FakeNotificationServer(name="Xfce Notify Daemon")
        self.show()
        self.assertEqual(self.server.sent[0]["actions"], ["ignore", "Ignore", "rip", "Rip"])
        self.server.emit("ActionInvoked", 7, "rip")
        self.assertEqual(self.answers, [True])

    def test_rip_and_ignore_buttons_answer(self) -> None:
        for action, answer in (("rip", True), ("ignore", False)):
            with self.subTest(action):
                self.answers.clear()
                self.show()
                self.server.emit("ActionInvoked", 7, action)
                self.server.emit("ActionInvoked", 7, action)  # a second signal no longer counts
                self.assertEqual(self.answers, [answer])

    def test_click_on_the_body_shows_the_window(self) -> None:
        self.show()
        self.server.emit("ActionInvoked", 7, "default")
        self.server.emit("ActivationToken", 7, "token-42")
        self.server.emit("ActionInvoked", 7, "default")
        self.server.emit("ActivationToken", 8, "token-of-another-notification")
        self.server.emit("ActionInvoked", 7, "default")
        self.assertEqual((self.shown, self.answers), ([None, "token-42", None], []))

    def test_signals_of_other_notifications_are_ignored(self) -> None:
        self.show()
        self.server.emit("ActionInvoked", 8, "rip")
        self.server.emit("NotificationClosed", 8, 2)
        self.assertEqual(self.answers, [])

    def test_answer_in_the_window_closes_the_notification(self) -> None:
        self.show()
        self.notification.close()
        self.notification.close()
        self.server.emit("ActionInvoked", 7, "rip")  # arrived too late
        self.assertEqual((self.server.closed, self.answers), ([7], []))

    def test_dismissed_notification_is_not_closed_again(self) -> None:
        self.show()
        self.server.emit("NotificationClosed", 7, 2)
        self.notification.close()
        self.assertEqual(self.server.closed, [])

    def test_server_without_buttons_or_markup(self) -> None:
        self.server = FakeNotificationServer(capabilities=("body",))
        self.show()
        self.assertEqual(self.server.sent[0]["actions"], [])
        self.assertEqual(self.server.sent[0]["body"], "A video DVD was inserted: FILM & co")

    def test_missing_server_leaves_the_window_alone(self) -> None:
        def no_server() -> FakeNotificationServer:
            raise NotificationError("no session bus")

        QuestionNotification(no_server).show("Grinrip", "text", ICON, self.answers.append, self.shown.append)
        for method in ("capabilities", "server_name", "notify"):
            with self.subTest(method):
                self.server.fail_on = method
                self.show()
                self.notification.close()
        self.assertEqual(self.server.closed, [])

    def test_failed_close_is_ignored(self) -> None:
        self.show()
        self.server.fail_on = "close"
        self.notification.close()


if __name__ == "__main__":
    unittest.main()
