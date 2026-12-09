"""Subtitle units of a title, gathered sector by sector from its VOB files.

The title VOBs are MPEG program streams cut into 2048-byte sectors. Each video
unit (VOBU) starts with a navigation pack, which gives its cell, its elapsed
time in the cell and the PTS of its start: the time of a subtitle in the film
is therefore the start of its cell in the film (ifo.py) + the elapsed time
of its VOBU + (its PTS - the PTS of the VOBU). Sectors of cells the title does
not play (other angles) are skipped. A subtitle unit can span several packets;
only the first one has a PTS, and the first 2 bytes give the size of the unit.
Pure logic: the sectors are passed one by one (dvd_read.py reads them).
"""

from dataclasses import dataclass

from grinrip.disc.ifo import Cell, bcd_time, u16, u32

SECTOR = 2048
PACK_START = b"\x00\x00\x01\xba"
PACKET_START = b"\x00\x00\x01"
NAVIGATION = b"\x00\x00\x01\xbf"  # PCI then DSI packets of a navigation pack
PCI_OFFSET, DSI_OFFSET = 0x26, 0x400
PRIVATE_STREAM_1 = 0xBD
FIRST_SUBTITLE_STREAM = 0x20  # substreams 0x20 to 0x3F: subtitle streams 0 to 31
PTS_CLOCK = 90000


@dataclass(frozen=True)
class SubtitleUnit:
    time: float  # start of display in the film, in seconds
    data: bytes  # the whole unit, as on the DVD


class SubtitleCollector:
    """Receives the sectors of a title in disc order; keeps the units of the wanted streams."""

    def __init__(self, cells: tuple[Cell, ...], streams: set[int], stop_after: float | None = None) -> None:
        self._cell_start = {(c.vob_id, c.cell_id): c.start for c in cells}
        self._streams = streams
        self._stop_after = stop_after
        self._vobu: tuple[float, int] | None = None  # (film time of its start, its start PTS)
        self._pending: dict[int, tuple[float, bytearray]] = {}
        self.units: dict[int, list[SubtitleUnit]] = {stream: [] for stream in streams}
        self.finished = False  # beyond `stop_after`: the rest is not needed

    def add_sector(self, sector: bytes) -> None:
        if len(sector) != SECTOR or not sector.startswith(PACK_START):
            return
        if sector[PCI_OFFSET:PCI_OFFSET + 4] == NAVIGATION and sector[DSI_OFFSET:DSI_OFFSET + 4] == NAVIGATION:
            self._navigation(sector)
        elif self._vobu is not None:
            self._packets(sector)

    def _navigation(self, sector: bytes) -> None:
        cell = (u16(sector, 0x41F), sector[0x422])  # DSI: VOB and cell identifiers
        start = self._cell_start.get(cell)
        if start is None:
            self._vobu = None  # cell not played by the title
            return
        self._vobu = (start + bcd_time(sector[0x423:0x427]), u32(sector, 0x39))  # c_eltm, vobu_s_ptm
        if self._stop_after is not None and self._vobu[0] > self._stop_after:
            self.finished = True

    def _packets(self, sector: bytes) -> None:
        position = 14 + (sector[13] & 7)  # after the pack header and its stuffing
        while position + 9 < SECTOR and sector[position:position + 3] == PACKET_START:
            end = position + 6 + u16(sector, position + 4)
            if sector[position + 3] == PRIVATE_STREAM_1:
                payload = position + 9 + sector[position + 8]
                stream = sector[payload] - FIRST_SUBTITLE_STREAM
                if stream in self._streams:
                    has_pts = bool(sector[position + 7] & 0x80)
                    self._add(stream, _pts(sector, position + 9) if has_pts else None, sector[payload + 1:end])
            position = end

    def _add(self, stream: int, pts: int | None, data: bytes) -> None:
        assert self._vobu is not None
        if pts is not None:  # first packet of a unit; an unfinished previous one is dropped
            self._pending[stream] = (self._vobu[0] + (pts - self._vobu[1]) / PTS_CLOCK, bytearray())
        if stream not in self._pending:
            return
        time, unit = self._pending[stream]
        unit += data
        size = u16(unit, 0)
        if len(unit) >= size >= 4:
            del self._pending[stream]
            if self._stop_after is None or time <= self._stop_after:
                self.units[stream].append(SubtitleUnit(time, bytes(unit[:size])))


def _pts(sector: bytes, offset: int) -> int:
    """33-bit timestamp spread over 5 bytes of the packet header."""
    p = sector[offset:offset + 5]
    return ((p[0] >> 1) & 7) << 30 | p[1] << 22 | (p[2] >> 1) << 15 | p[3] << 7 | p[4] >> 1
