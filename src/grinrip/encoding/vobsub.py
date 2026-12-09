"""A subtitle track in VobSub format: .sub file (the units, in MPEG-PS packs) and .idx file (text).

The .idx file gives the size of the picture, the palette, the language and,
for each unit, its time and its position in the .sub file; mkvmerge reads
both to add the track to the film (mux.py). The units are written as they
are on the DVD, each in its own 2048-byte packs, the first one with its PTS.
Pure logic: the files are returned as text and bytes.
"""

from dataclasses import dataclass

from grinrip.disc.ifo import WIDTH
from grinrip.disc.vob_subtitles import SubtitleUnit

PACK_SIZE = 2048
PTS_CLOCK = 90000
MUX_RATE = 0x0189C3  # 10.08 Mbit/s, the rate of DVDs
SUBSTREAM = 0x20  # every track is written as subtitle stream 0
MAX_FIRST_PAYLOAD = PACK_SIZE - 14 - 9 - 5 - 1  # pack header, PES header, PTS, substream
MAX_NEXT_PAYLOAD = PACK_SIZE - 14 - 9 - 1


@dataclass(frozen=True)
class VobSub:
    idx: str
    sub: bytes


def write_vobsub(units: list[SubtitleUnit], palette: tuple[int, ...], height: int, language: str) -> VobSub:
    """The track's two files; `language`: ISO 639-1 code ("fr")."""
    sub = bytearray()
    lines = []
    for unit in units:
        lines.append(f"timestamp: {_timestamp(unit.time)}, filepos: {len(sub):09x}")
        sub += _packs(unit)
    header = [
        f"size: {WIDTH}x{height}",
        "org: 0, 0",
        "scale: 100%, 100%",
        "alpha: 100%",
        "smooth: OFF",
        "fadein/out: 50, 50",
        "align: OFF at LEFT TOP",
        "time offset: 0",
        "forced subs: OFF",
        "palette: " + ", ".join(f"{colour:06x}" for colour in palette),
        "custom colors: OFF, tridx: 0000, colors: 000000, 000000, 000000, 000000",
        "langidx: 0",
        f"id: {language}, index: 0",
    ]
    return VobSub("# VobSub index file, v7 (written by grinrip)\n" + "\n".join(header + lines) + "\n", bytes(sub))


def _timestamp(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, rest = divmod(milliseconds, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    return f"{hours:02d}:{minutes:02d}:{rest // 1000:02d}:{rest % 1000:03d}"


def _packs(unit: SubtitleUnit) -> bytes:
    """The unit cut into 2048-byte packs; only the first packet carries the PTS."""
    pts = max(0, round(unit.time * PTS_CLOCK))
    data, packs, first = unit.data, bytearray(), True
    while data or first:
        room = MAX_FIRST_PAYLOAD if first else MAX_NEXT_PAYLOAD
        chunk, data = data[:room], data[room:]
        packs += _pack(pts, chunk, room - len(chunk), first)
        first = False
    return bytes(packs)


def _pack(pts: int, chunk: bytes, free: int, with_pts: bool) -> bytes:
    """One pack: header, private stream 1 packet, then padding up to 2048 bytes."""
    stuffing = free if free < 6 else 0  # too small for a padding packet: stuffing in the PES header
    header_data = (_timestamp_bytes(0b0010, pts) if with_pts else b"") + b"\xff" * stuffing
    pes_body = bytes([0x81, 0x80 if with_pts else 0x00, len(header_data)]) + header_data + bytes([SUBSTREAM]) + chunk
    pack = _pack_header(pts) + b"\x00\x00\x01\xbd" + len(pes_body).to_bytes(2, "big") + pes_body
    padding = PACK_SIZE - len(pack)
    if padding:
        pack += b"\x00\x00\x01\xbe" + (padding - 6).to_bytes(2, "big") + b"\xff" * (padding - 6)
    return pack


def _pack_header(scr: int) -> bytes:
    """MPEG-2 pack header: system clock (SCR) and mux rate, no stuffing."""
    clock = bytes([
        0x44 | ((scr >> 27) & 0x38) | ((scr >> 28) & 0x03),
        (scr >> 20) & 0xFF,
        0x04 | ((scr >> 12) & 0xF8) | ((scr >> 13) & 0x03),
        (scr >> 5) & 0xFF,
        0x04 | ((scr << 3) & 0xF8),
        0x01,
    ])
    rate = bytes([(MUX_RATE >> 14) & 0xFF, (MUX_RATE >> 6) & 0xFF, ((MUX_RATE << 2) & 0xFC) | 0x03])
    return b"\x00\x00\x01\xba" + clock + rate + b"\xf8"


def _timestamp_bytes(prefix: int, value: int) -> bytes:
    """33-bit PTS in 5 bytes, with its 4-bit prefix and marker bits."""
    return bytes([
        (prefix << 4) | ((value >> 29) & 0x0E) | 0x01,
        (value >> 22) & 0xFF,
        ((value >> 14) & 0xFE) | 0x01,
        (value >> 7) & 0xFF,
        ((value << 1) & 0xFE) | 0x01,
    ])
