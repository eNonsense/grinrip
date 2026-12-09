"""Tests of the external tool interfaces (services.py): the real implementations
assembled by cli.py and the fake implementations of the tests follow them."""

import inspect
import typing
import unittest

from grinrip import services
from grinrip.cli import real_services
from grinrip.disc.udisks import Udisks
from grinrip.disc.watch import RipProcess
from tests import fakes

INTERFACES = {
    "ui": (services.UserInterface, fakes.FakeUi),
    "drive": (services.Drive, fakes.FakeDrive),
    "handbrake": (services.HandBrake, fakes.FakeHandBrake),
    "dvd": (services.DvdReader, fakes.FakeDvdReader),
    "muxer": (services.Muxer, fakes.FakeMuxer),
    "network_copy": (services.NetworkCopy, fakes.FakeNetworkCopy),
    "file_manager": (services.FileManager, fakes.FakeFileManager),
    "movie_database": (services.MovieDatabase, fakes.FakeMovieDatabase),
}


def methods(interface: type) -> dict[str, inspect.Signature]:
    """Public methods of an interface, with their signature."""
    return {name: inspect.signature(member) for name, member in vars(interface).items()
            if callable(member) and not name.startswith("_")}


def parameter_names(signature: inspect.Signature) -> list[str]:
    return [name for name in signature.parameters if name != "self"]


class ServicesTest(unittest.TestCase):
    def test_every_service_has_an_interface(self) -> None:
        fields = set(typing.get_type_hints(services.Services)) - {"clock"}
        self.assertEqual(fields, set(INTERFACES))

    def check_implementation(self, implementation: type, interface: type) -> None:
        for name, signature in methods(interface).items():
            with self.subTest(implementation=implementation.__name__, method=name):
                self.assertTrue(hasattr(implementation, name))
                self.assertEqual(parameter_names(inspect.signature(getattr(implementation, name))),
                                 parameter_names(signature))

    def test_real_implementations_follow_their_interface(self) -> None:
        real = real_services()
        for field, (interface, _) in INTERFACES.items():
            self.check_implementation(type(getattr(real, field)), interface)
        self.assertTrue(callable(real.clock))

    def test_fake_implementations_follow_their_interface(self) -> None:
        for interface, fake in INTERFACES.values():
            self.check_implementation(fake, interface)

    def test_watch_implementations_follow_their_interface(self) -> None:
        for implementation in (Udisks, fakes.FakeDiscMonitor):
            self.check_implementation(implementation, services.DiscMonitor)
        for implementation in (RipProcess, fakes.FakeRipLauncher):
            self.check_implementation(implementation, services.RipLauncher)


if __name__ == "__main__":
    unittest.main()
