"""Tests de l'analyse des arguments (cli.py)."""

import contextlib
import io
import unittest

from grinrip.cli import build_parser


class ParserTest(unittest.TestCase):
    def test_rip_requires_mount_point(self) -> None:
        args = build_parser().parse_args(["rip", "/media/dvd"])
        self.assertEqual(args.command, "rip")
        self.assertEqual(args.mount_point, "/media/dvd")

    def test_setup_undo_flag(self) -> None:
        self.assertTrue(build_parser().parse_args(["setup", "--undo"]).undo)
        self.assertFalse(build_parser().parse_args(["setup"]).undo)

    def test_command_is_mandatory(self) -> None:
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            build_parser().parse_args([])


if __name__ == "__main__":
    unittest.main()
