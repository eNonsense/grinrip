"""Tests des interfaces des outils extérieurs (services.py) : les implémentations réelles
assemblées par cli.py et les implémentations factices des tests les respectent."""

import inspect
import typing
import unittest

from grinrip import services
from grinrip.cli import real_services
from tests import fakes

INTERFACES = {
    "ui": (services.UserInterface, fakes.FakeUi),
    "drive": (services.Drive, fakes.FakeDrive),
    "handbrake": (services.HandBrake, fakes.FakeHandBrake),
    "network_copy": (services.NetworkCopy, fakes.FakeNetworkCopy),
    "file_manager": (services.FileManager, fakes.FakeFileManager),
    "movie_database": (services.MovieDatabase, fakes.FakeMovieDatabase),
}


def methods(interface: type) -> dict[str, inspect.Signature]:
    """Méthodes publiques d'une interface, avec leur signature."""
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


if __name__ == "__main__":
    unittest.main()
