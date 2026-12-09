"""Print the apt packages that grinrip depends on, read from system/deps.py.

Runs while a container image is built, before grinrip's dependencies are
installed: it reads deps.py as text (ast) instead of importing it, so that it
needs neither the grinrip package nor its imports. One package per line, in
order, without duplicates.

Usage: python3 apt_packages.py DEPS_PY [--exclude PACKAGE]...
"""

import argparse
import ast
from pathlib import Path

PACKAGE_POSITION = 2  # Dependency(name, purpose, package, ...)


def dependency_packages(source: str) -> list[str]:
    """Packages named by the Dependency(...) calls of the source, in order, without duplicates."""
    packages: dict[str, None] = {}
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "Dependency":
            packages[_package_argument(node)] = None
    return list(packages)


def _package_argument(call: ast.Call) -> str:
    for keyword in call.keywords:
        if keyword.arg == "package":
            return ast.literal_eval(keyword.value)
    return ast.literal_eval(call.args[PACKAGE_POSITION])


def main() -> None:
    parser = argparse.ArgumentParser(description="apt packages of grinrip's dependencies")
    parser.add_argument("deps_py", type=Path)
    parser.add_argument("--exclude", action="append", default=[], metavar="PACKAGE")
    args = parser.parse_args()
    for package in dependency_packages(args.deps_py.read_text(encoding="utf-8")):
        if package not in args.exclude:
            print(package)


if __name__ == "__main__":
    main()
