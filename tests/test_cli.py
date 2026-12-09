"""Tests of the argument parsing (cli.py)."""

import contextlib
import io
import unittest
from pathlib import Path

from grinrip.cli import build_parser


class ParserTest(unittest.TestCase):
    def test_rip_requires_mount_point(self) -> None:
        args = build_parser().parse_args(["rip", "/media/dvd"])
        self.assertEqual(args.command, "rip")
        self.assertEqual(args.mount_point, Path("/media/dvd"))
        self.assertIsNone(args.extrait)
        self.assertEqual(build_parser().parse_args(["rip", "/media/dvd", "--extrait", "60"]).extrait, 60)

    def test_setup_is_gone(self) -> None:  # replaced by the Debian package
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            build_parser().parse_args(["setup"])

    def test_command_is_mandatory(self) -> None:
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            build_parser().parse_args([])


if __name__ == "__main__":
    unittest.main()
