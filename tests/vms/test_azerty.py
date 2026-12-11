"""Tests of azerty.py: text typed on the French keyboard of the VMs."""

import unittest

from tests.vms.azerty import ALTGR, SHIFT, keys_for


class KeysForTest(unittest.TestCase):
    def test_letters_moved_on_azerty(self) -> None:
        self.assertEqual(keys_for("a"), ["q"])
        self.assertEqual(keys_for("Z"), [SHIFT, "w"])
        self.assertEqual(keys_for("m"), ["semicolon"])
        self.assertEqual(keys_for("g"), ["g"])

    def test_digits_need_shift(self) -> None:
        self.assertEqual(keys_for("7"), [SHIFT, "7"])
        self.assertEqual(keys_for("é"), ["2"])

    def test_punctuation_and_altgr(self) -> None:
        self.assertEqual(keys_for("."), [SHIFT, "comma"])
        self.assertEqual(keys_for("/"), [SHIFT, "dot"])
        self.assertEqual(keys_for("@"), [ALTGR, "0"])
        self.assertEqual(keys_for(" "), ["spc"])

    def test_unknown_character(self) -> None:
        with self.assertRaises(ValueError):
            keys_for("ñ")


if __name__ == "__main__":
    unittest.main()
