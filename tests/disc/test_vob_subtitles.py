"""Tests of the gathering of subtitle units from the sectors of a title (disc/vob_subtitles.py)."""

import unittest

from grinrip.disc.ifo import Cell
from grinrip.disc.vob_subtitles import SubtitleCollector, SubtitleUnit

PACK_HEADER = b"\x00\x00\x01\xba" + b"\x44\x00\x04\x00\x04\x01\x01\x89\xc3\xf8"  # 14 bytes, no stuffing
CELLS = (Cell(1, 1, 0.0, 0, 99), Cell(2, 1, 100.0, 100, 199))  # the second one starts at 100 s in the film


def bcd(seconds: int) -> bytes:
    """Elapsed time hh mm ss ff in BCD, 25 fps."""
    def to_bcd(value: int) -> int:
        return (value // 10) << 4 | value % 10

    return bytes([to_bcd(seconds // 3600), to_bcd(seconds // 60 % 60), to_bcd(seconds % 60), 0x40])


def navigation(vob_id: int, cell_id: int, elapsed: int, start_pts: int) -> bytes:
    """Navigation pack of a VOBU: PCI (start PTS) and DSI (cell, elapsed time in the cell)."""
    sector = bytearray(PACK_HEADER + bytes(2048 - 14))
    sector[0x26:0x2A] = sector[0x400:0x404] = b"\x00\x00\x01\xbf"
    sector[0x39:0x3D] = start_pts.to_bytes(4, "big")
    sector[0x41F:0x421] = vob_id.to_bytes(2, "big")
    sector[0x422] = cell_id
    sector[0x423:0x427] = bcd(elapsed)
    return bytes(sector)


def pts_bytes(value: int) -> bytes:
    return bytes([0x21 | ((value >> 29) & 0x0E), (value >> 22) & 0xFF, ((value >> 14) & 0xFE) | 1,
                  (value >> 7) & 0xFF, ((value << 1) & 0xFE) | 1])


def subtitle(stream: int, data: bytes, pts: int | None = None) -> bytes:
    """Sector with one subtitle packet of DVD stream `stream`, then padding."""
    header = pts_bytes(pts) if pts is not None else b""
    body = bytes([0x81, 0x80 if pts is not None else 0, len(header)]) + header + bytes([0x20 + stream]) + data
    sector = PACK_HEADER + b"\x00\x00\x01\xbd" + len(body).to_bytes(2, "big") + body
    padding = 2048 - len(sector)
    return sector + b"\x00\x00\x01\xbe" + (padding - 6).to_bytes(2, "big") + b"\xff" * (padding - 6)


def unit(size: int) -> bytes:
    return size.to_bytes(2, "big") + bytes(i % 256 for i in range(size - 2))


class CollectorTest(unittest.TestCase):
    def collect(self, sectors: list[bytes], streams: set[int] | None = None,
                stop_after: float | None = None) -> SubtitleCollector:
        collector = SubtitleCollector(CELLS, streams or {0}, stop_after)
        for sector in sectors:
            collector.add_sector(sector)
        return collector

    def test_time_in_the_film(self) -> None:
        """Start of the cell (100 s) + elapsed time of the VOBU (20 s) + PTS after the VOBU start (1.5 s)."""
        collector = self.collect([navigation(2, 1, 20, 900_000), subtitle(0, unit(40), 900_000 + 135_000)])
        self.assertEqual(collector.units[0], [SubtitleUnit(121.5, unit(40))])

    def test_unit_spread_over_two_packets(self) -> None:
        data = unit(3000)
        collector = self.collect([navigation(1, 1, 0, 0), subtitle(0, data[:2000], 90_000), subtitle(0, data[2000:])])
        self.assertEqual(collector.units[0], [SubtitleUnit(1.0, data)])

    def test_cell_of_another_angle_is_skipped(self) -> None:
        collector = self.collect([navigation(3, 1, 0, 0), subtitle(0, unit(40), 90_000)])
        self.assertEqual(collector.units[0], [])

    def test_stream_not_wanted(self) -> None:
        collector = self.collect([navigation(1, 1, 0, 0), subtitle(1, unit(40), 90_000)], streams={0})
        self.assertEqual(collector.units, {0: []})

    def test_unfinished_unit_is_dropped(self) -> None:
        collector = self.collect([navigation(1, 1, 0, 0), subtitle(0, unit(3000)[:2000], 90_000),
                                  subtitle(0, unit(40), 180_000)])
        self.assertEqual(collector.units[0], [SubtitleUnit(2.0, unit(40))])

    def test_excerpt(self) -> None:
        collector = self.collect([navigation(1, 1, 0, 0), subtitle(0, unit(40), 90_000),
                                  subtitle(0, unit(40), 90_000 * 50), navigation(1, 1, 60, 90_000 * 60)],
                                 stop_after=30)
        self.assertEqual([u.time for u in collector.units[0]], [1.0])
        self.assertTrue(collector.finished)

    def test_packets_before_the_first_navigation_pack_are_ignored(self) -> None:
        self.assertEqual(self.collect([subtitle(0, unit(40), 90_000)]).units[0], [])


if __name__ == "__main__":
    unittest.main()
