"""Layout of a DVD title, read from its IFO files: cells, palette, picture, subtitle streams.

The subtitles are read from the DVD by grinrip (dvd_read.py, vob_subtitles.py):
this module says where the title is on the disc and how its time runs. The IFO
files are not encrypted. Format: the DVD-Video specification, as libdvdread
reads it (ifo_types.h). Pure logic: the files are passed as bytes.
"""

from collections.abc import Callable
from dataclasses import dataclass

SECTOR = 2048
NTSC_HEIGHT, PAL_HEIGHT = 480, 576
WIDTH = 720


class IfoError(Exception):
    """IFO file that cannot be read; the message is meant for the log."""


@dataclass(frozen=True)
class Cell:
    """A cell played by the title: a piece of video, with its place in the film and on the disc."""

    vob_id: int
    cell_id: int
    start: float  # time of its start in the film, in seconds
    first_sector: int  # sectors counted from the start of the title VOBs (VTS_xx_1.VOB)
    last_sector: int


@dataclass(frozen=True)
class TitleLayout:
    vts: int  # title set number: files VTS_xx_*
    cells: tuple[Cell, ...]  # in playing order, first angle only
    duration: float  # seconds
    palette: tuple[int, ...]  # 16 colours 0xRRGGBB, for the subtitles
    height: int  # 576 (PAL) or 480 (NTSC); width WIDTH
    subtitle_streams: tuple[int, ...]  # DVD stream (0 to 31) of each HandBrake subtitle track, in order

    @property
    def sectors(self) -> tuple[int, int]:
        """First and last sector to read to go through every cell."""
        return min(c.first_sector for c in self.cells), max(c.last_sector for c in self.cells)

    @property
    def size(self) -> int:
        """Bytes to read to go through every cell."""
        first, last = self.sectors
        return (last - first + 1) * SECTOR


def read_layout(video_ts_ifo: bytes, vts_ifo_for: Callable[[int], bytes], title: int) -> TitleLayout:
    """Layout of title `title` (1 = first, HandBrake's numbering); `vts_ifo_for(n)` gives VTS_nn_0.IFO."""
    try:
        table = u32(video_ts_ifo, 0xC4) * SECTOR  # TT_SRPT: number of titles, then one 12-byte entry per title
        if not 1 <= title <= u16(video_ts_ifo, table):
            raise ValueError("no such title")
        entry = table + 8 + (title - 1) * 12
        vts, vts_title = video_ts_ifo[entry + 6], video_ts_ifo[entry + 7]
        ifo = vts_ifo_for(vts)
        pgc = _title_pgc(ifo, vts_title)
        cells, duration = _cells(ifo, pgc)
        return TitleLayout(vts, cells, duration, _palette(ifo, pgc), _height(ifo), _subtitle_streams(ifo, pgc))
    except (IndexError, ValueError) as error:
        raise IfoError(f"title {title}: unreadable IFO ({error})") from error


def _title_pgc(ifo: bytes, vts_title: int) -> int:
    """Offset of the program chain (PGC) that plays the title: the one of its first chapter."""
    ptt = u32(ifo, 0xC8) * SECTOR  # VTS_PTT_SRPT
    first_chapter = ptt + u32(ifo, ptt + 8 + (vts_title - 1) * 4)
    pgc_number = u16(ifo, first_chapter)
    pgcit = u32(ifo, 0xCC) * SECTOR  # VTS_PGCITI
    if not 1 <= pgc_number <= u16(ifo, pgcit):
        raise ValueError(f"PGC {pgc_number} missing")
    return pgcit + u32(ifo, pgcit + 8 + (pgc_number - 1) * 8 + 4)


def _cells(ifo: bytes, pgc: int) -> tuple[tuple[Cell, ...], float]:
    """Cells played, with their start in the film; in an angle block, only the first angle is played."""
    playback, position = pgc + u16(ifo, pgc + 0xE8), pgc + u16(ifo, pgc + 0xEA)
    cells, elapsed = [], 0.0
    for index in range(ifo[pgc + 3]):
        entry = ifo[playback + index * 24:playback + index * 24 + 24]
        block_mode, block_type = entry[0] >> 6, (entry[0] >> 4) & 3
        if block_type == 1 and block_mode != 1:  # angle block, other than the first angle
            continue
        vob_id, cell_id = u16(ifo, position + index * 4), ifo[position + index * 4 + 3]
        cells.append(Cell(vob_id, cell_id, elapsed, u32(entry, 8), u32(entry, 20)))
        elapsed += bcd_time(entry[4:8])
    if not cells:
        raise ValueError("no cell")
    return tuple(cells), elapsed


def _palette(ifo: bytes, pgc: int) -> tuple[int, ...]:
    """The 16 colours of the PGC, stored as (0, Y, Cr, Cb), converted to RGB."""
    return tuple(ycrcb_to_rgb(*ifo[pgc + 0xA4 + i * 4 + 1:pgc + 0xA4 + i * 4 + 4]) for i in range(16))


def _height(ifo: bytes) -> int:
    return PAL_HEIGHT if (ifo[0x200] >> 4) & 3 == 1 else NTSC_HEIGHT


def _subtitle_streams(ifo: bytes, pgc: int) -> tuple[int, ...]:
    """DVD streams in HandBrake's track order (libhb/dvdnav.c, 1.7): for each active stream of the PGC,
    Wide Screen, then Letterbox and Pan&Scan if permitted, for a 16:9 picture; 4:3 otherwise.
    A stream already listed is not listed again."""
    widescreen, permitted = (ifo[0x200] >> 2) & 3, ifo[0x200] & 3
    streams: list[int] = []
    for index in range(u16(ifo, 0x254)):
        control = u32(ifo, pgc + 0x1C + index * 4)
        if not control & 0x80000000:
            continue
        if widescreen:
            shifts = [16] + ([8] if not permitted & 1 else []) + ([0] if not permitted & 2 else [])
        else:
            shifts = [24]
        for shift in shifts:
            stream = (control >> shift) & 0x1F
            if stream not in streams:
                streams.append(stream)
    return tuple(streams)


def bcd_time(data: bytes) -> float:
    """hh mm ss ff in BCD; the 2 high bits of ff give the frame rate (01: 25 fps, 11: 29.97 fps)."""
    rate = 25 if data[3] >> 6 == 1 else 30000 / 1001
    return _bcd(data[0]) * 3600 + _bcd(data[1]) * 60 + _bcd(data[2]) + _bcd(data[3] & 0x3F) / rate


def ycrcb_to_rgb(y: int, cr: int, cb: int) -> int:
    """DVD colour (ITU-R BT.601, video range: Y from 16 to 235) to 0xRRGGBB, as HandBrake converts it."""
    def clamp(value: float) -> int:
        return max(0, min(255, int(value)))

    luma = 1.164 * (y - 16)
    red = clamp(luma + 1.596 * (cr - 128))
    green = clamp(luma - 0.813 * (cr - 128) - 0.391 * (cb - 128))
    blue = clamp(luma + 2.018 * (cb - 128))
    return red << 16 | green << 8 | blue


def u16(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset:offset + 2], "big")


def u32(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset:offset + 4], "big")


def _bcd(value: int) -> int:
    return (value >> 4) * 10 + (value & 15)
