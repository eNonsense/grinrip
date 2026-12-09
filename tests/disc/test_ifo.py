"""Tests of the title layout read from the IFO files (disc/ifo.py), on those of Star Wars VI."""

import unittest

from grinrip.disc.ifo import IfoError, bcd_time, read_layout, ycrcb_to_rgb
from tests import FIXTURES

FOLDER = FIXTURES / "star_wars_episode_vi"


def layout(title: int = 1):
    return read_layout((FOLDER / "VIDEO_TS.IFO").read_bytes(),
                       lambda vts: (FOLDER / f"VTS_{vts:02d}_0.IFO").read_bytes(), title)


class StarWarsVITest(unittest.TestCase):
    def setUp(self) -> None:
        self.layout = layout()

    def test_title_set_and_duration(self) -> None:
        """Same duration as HandBrake (2 h 09 min 15 s): the second angle of the opening is not counted."""
        self.assertEqual(self.layout.vts, 4)
        self.assertAlmostEqual(self.layout.duration, 7755.32, places=2)
        self.assertEqual(self.layout.height, 576)

    def test_cells_first_angle_only(self) -> None:
        cells = self.layout.cells
        self.assertEqual(len(cells), 60)  # 62 in the PGC, 2 of them second angle
        self.assertEqual([(c.vob_id, c.cell_id, round(c.start, 2)) for c in cells[:4]],
                         [(1, 1, 0.0), (2, 1, 20.0), (2, 2, 111.12), (4, 1, 137.64)])
        self.assertNotIn(3, {c.vob_id for c in cells})
        self.assertEqual(self.layout.sectors, (0, 3652723))

    def test_subtitle_streams_in_handbrake_order(self) -> None:
        """18 HandBrake tracks: each language in Wide Screen then Letterbox; tracks 15 to 18 are the forced ones."""
        streams = self.layout.subtitle_streams
        self.assertEqual(len(streams), 18)
        self.assertEqual(streams[:2], (0x00, 0x01))  # English Wide Screen, Letterbox
        self.assertEqual(streams[14:], (0x0E, 0x0F, 0x10, 0x11))  # ids 0x2ebd to 0x31bd in HandBrake's log

    def test_palette_like_handbrake(self) -> None:
        """Same colours as in the .idx file written by HandBrake for this DVD."""
        self.assertEqual(self.layout.palette[:4], (0x000000, 0x000000, 0xCBCBCB, 0x000000))

    def test_unknown_title(self) -> None:
        with self.assertRaises(IfoError):
            layout(99)


class ConversionTest(unittest.TestCase):
    def test_bcd_time(self) -> None:
        self.assertAlmostEqual(bcd_time(bytes([0x01, 0x02, 0x03, 0x40 | 0x05])), 3723 + 5 / 25)  # 25 fps
        self.assertAlmostEqual(bcd_time(bytes([0x00, 0x00, 0x01, 0xC0 | 0x15])), 1 + 15 * 1001 / 30000)

    def test_colours(self) -> None:
        self.assertEqual(ycrcb_to_rgb(16, 128, 128), 0x000000)
        self.assertEqual(ycrcb_to_rgb(235, 128, 128), 0xFEFEFE)
        self.assertGreater(ycrcb_to_rgb(81, 240, 90) >> 16, 0xF0)  # red


if __name__ == "__main__":
    unittest.main()
