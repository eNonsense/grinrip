"""Tests of the VobSub files (encoding/vobsub.py): read back like a VOB by the collector of the DVD."""

import unittest

from grinrip.disc.ifo import Cell
from grinrip.disc.vob_subtitles import SubtitleCollector, SubtitleUnit
from grinrip.encoding.vobsub import PACK_SIZE, write_vobsub

PALETTE = tuple(range(16))


def navigation() -> bytes:
    """Navigation pack at the start of the film, so that the collector accepts the packs that follow."""
    sector = bytearray(b"\x00\x00\x01\xba\x44\x00\x04\x00\x04\x01\x01\x89\xc3\xf8" + bytes(PACK_SIZE - 14))
    sector[0x26:0x2A] = sector[0x400:0x404] = b"\x00\x00\x01\xbf"
    sector[0x41F:0x421] = (1).to_bytes(2, "big")
    sector[0x422] = 1
    sector[0x423:0x427] = b"\x00\x00\x00\x40"
    return bytes(sector)


def unit(size: int) -> bytes:
    return size.to_bytes(2, "big") + bytes(i % 251 for i in range(size - 2))


class VobSubTest(unittest.TestCase):
    def test_index(self) -> None:
        vobsub = write_vobsub([SubtitleUnit(142.76, unit(100)), SubtitleUnit(3725.5, unit(5000))], PALETTE, 576, "fr")
        lines = vobsub.idx.splitlines()
        self.assertIn("size: 720x576", lines)
        self.assertIn("palette: 000000, 000001, 000002, 000003, 000004, 000005, 000006, 000007, 000008, 000009, "
                      "00000a, 00000b, 00000c, 00000d, 00000e, 00000f", lines)
        self.assertIn("id: fr, index: 0", lines)
        self.assertEqual(lines[-2:], ["timestamp: 00:02:22:760, filepos: 000000000",
                                      "timestamp: 01:02:05:500, filepos: 000000800"])
        self.assertEqual(len(vobsub.sub), PACK_SIZE * 4)  # 1 pack, then 3 for 5000 bytes

    def test_packs_read_back_with_the_same_times_and_data(self) -> None:
        units = [SubtitleUnit(1.5, unit(100)), SubtitleUnit(10.0, unit(5000)), SubtitleUnit(20.0, unit(2016))]  # 3 bytes free: stuffing
        sub = write_vobsub(units, PALETTE, 576, "fr").sub
        collector = SubtitleCollector((Cell(1, 1, 0.0, 0, 99),), {0})
        for sector in [navigation()] + [sub[i:i + PACK_SIZE] for i in range(0, len(sub), PACK_SIZE)]:
            self.assertEqual(len(sector), PACK_SIZE)
            collector.add_sector(sector)
        self.assertEqual(collector.units[0], units)


if __name__ == "__main__":
    unittest.main()
