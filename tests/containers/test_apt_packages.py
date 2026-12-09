"""Tests of apt_packages.py: the container images install exactly grinrip's dependencies."""

import unittest
from pathlib import Path

from grinrip.system import deps
from tests.containers.apt_packages import dependency_packages

DEPS_PY = Path(deps.__file__)


class DependencyPackagesTest(unittest.TestCase):
    def test_same_packages_as_the_dependency_check(self) -> None:
        declared = [dependency.package for dependency in deps.BASE_DEPENDENCIES]
        for transfer in deps.TRANSFER_DEPENDENCIES.values():
            declared.extend(dependency.package for dependency in transfer)
        packages = dependency_packages(DEPS_PY.read_text(encoding="utf-8"))
        self.assertEqual(packages, list(dict.fromkeys(declared)))

    def test_package_given_by_keyword(self) -> None:
        source = 'A = (Dependency("x", "y", "first"), Dependency("z", "w", package="second"), Dependency("v", "u", "first"))'
        self.assertEqual(dependency_packages(source), ["first", "second"])


if __name__ == "__main__":
    unittest.main()
