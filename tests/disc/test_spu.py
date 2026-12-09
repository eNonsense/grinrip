"""Tests of the commands of a DVD subtitle unit (disc/spu.py)."""

import unittest

from grinrip.disc.spu import commands, is_empty, is_forced

# Unit put by Star Wars VI at the start of each cell: 4×8 pixels, contrast 0 (transparent), shown 0.03 s.
EMPTY = bytes.fromhex(
    "0042002445600030456000304560003045600030456000304560003045600030"
    "456000300000003c03cdef040000050640670640 6b0600040014 01ff0003003c02ff".replace(" ", ""))


def unit(*sequences: bytes) -> bytes:
    """Unit without image: its control sequences, each (delay 0) pointing to the next, the last to itself."""
    body, offsets, position = b"", [], 4
    for commands_ in sequences:
        offsets.append(position)
        position += 4 + len(commands_) + 1
    for index, commands_ in enumerate(sequences):
        following = offsets[min(index + 1, len(offsets) - 1)]
        body += b"\x00\x00" + following.to_bytes(2, "big") + commands_ + b"\xff"
    return (4 + len(body)).to_bytes(2, "big") + b"\x00\x04" + body


class SpuTest(unittest.TestCase):
    def test_empty_unit_of_the_dvd(self) -> None:
        self.assertEqual(len(EMPTY), 66)
        self.assertEqual([command.code for command in commands(EMPTY)], [3, 4, 5, 6, 1, 2])
        self.assertTrue(is_empty(EMPTY))
        self.assertFalse(is_forced(EMPTY))

    def test_visible_unit(self) -> None:
        visible = unit(b"\x03\xcd\xef\x04\xff\xf0\x01", b"\x02")
        self.assertFalse(is_empty(visible))
        self.assertFalse(is_forced(visible))

    def test_forced_image(self) -> None:
        self.assertTrue(is_forced(unit(b"\x04\xff\xf0\x00", b"\x02")))

    def test_contrast_changed_by_area_is_not_empty(self) -> None:
        self.assertFalse(is_empty(unit(b"\x04\x00\x00\x07\x00\x04\x00\x00\x01")))

    def test_without_contrast_is_not_empty(self) -> None:
        self.assertFalse(is_empty(unit(b"\x01")))

    def test_unknown_command_stops_the_reading(self) -> None:
        self.assertEqual([command.code for command in commands(unit(b"\x01\x99\x00"))], [1])

    def test_truncated_unit(self) -> None:
        self.assertEqual(commands(b"\x00\x08\x00\x40"), [])


if __name__ == "__main__":
    unittest.main()
