"""Reading of a title's subtitles on the DVD (DvdReader interface of services.py).

The IFO files are read as plain files. The VOB files are read through
libdvdread, called with ctypes (standard library): it is the library
HandBrake reads DVDs with, and it decrypts protected DVDs with libdvdcss.
"""

import ctypes
import ctypes.util
from collections.abc import Callable
from pathlib import Path

from grinrip.disc.ifo import SECTOR, IfoError, TitleLayout, read_layout
from grinrip.disc.vob_subtitles import SubtitleCollector, SubtitleUnit
from grinrip.encoding.encode import EncodeCancelled, EncodeError
from grinrip.i18n import _

TITLE_VOBS = 3  # dvd_read_domain_t DVD_READ_TITLE_VOBS
BLOCKS_PER_READ = 512  # 1 MiB

# Fraction read, from 0 to 1 → False to cancel.
ReadProgress = Callable[[float], bool]


class LibDvdRead:
    def read_layout(self, mount_point: Path, title: int) -> TitleLayout:
        """Cells, palette and subtitle streams of the title, from the IFO files."""
        try:
            return read_layout(_ifo(mount_point, "VIDEO_TS.IFO"),
                               lambda vts: _ifo(mount_point, f"VTS_{vts:02d}_0.IFO"), title)
        except (OSError, IfoError) as error:
            raise EncodeError(_("Cannot read the structure of the DVD: {error}").format(error=error)) from error

    def read_subtitles(self, mount_point: Path, layout: TitleLayout, streams: set[int],
                       stop_after: float | None, on_progress: ReadProgress) -> dict[int, list[SubtitleUnit]]:
        """Units of the subtitle streams `streams`, by stream; raise EncodeCancelled if cancelled."""
        collector = SubtitleCollector(layout.cells, streams, stop_after)
        first, last = layout.sectors
        with _TitleVobs(mount_point, layout.vts) as vobs:
            buffer = ctypes.create_string_buffer(BLOCKS_PER_READ * SECTOR)
            sector = first
            while sector <= last and not collector.finished:
                data = vobs.read(sector, min(BLOCKS_PER_READ, last - sector + 1), buffer)
                for start in range(0, len(data), SECTOR):
                    collector.add_sector(data[start:start + SECTOR])
                sector += len(data) // SECTOR
                if not on_progress((sector - first) / (last - first + 1)):
                    raise EncodeCancelled()
        return collector.units


def _ifo(mount_point: Path, name: str) -> bytes:
    """IFO file of the VIDEO_TS folder, whatever the case of the names on the disc."""
    for folder in (mount_point / "VIDEO_TS", mount_point / "video_ts"):
        for candidate in (name, name.lower()):
            if (folder / candidate).is_file():
                return (folder / candidate).read_bytes()
    raise OSError(f"{name} not found")


class _TitleVobs:
    """The VOB files of a title set (VTS_xx_1.VOB…), opened with libdvdread."""

    def __init__(self, mount_point: Path, vts: int) -> None:
        self._mount_point, self._vts = mount_point, vts
        self._lib = _load_libdvdread()
        self._dvd = self._file = None

    def __enter__(self) -> "_TitleVobs":
        self._dvd = self._lib.DVDOpen(str(self._mount_point).encode())
        if self._dvd:
            self._file = self._lib.DVDOpenFile(self._dvd, self._vts, TITLE_VOBS)
        if not self._file:
            self.__exit__()
            raise EncodeError(_("Cannot open the DVD to read its subtitles."))
        return self

    def __exit__(self, *exc_info: object) -> None:
        if self._file:
            self._lib.DVDCloseFile(self._file)
        if self._dvd:
            self._lib.DVDClose(self._dvd)
        self._dvd = self._file = None

    def read(self, sector: int, count: int, buffer: ctypes.Array) -> bytes:
        read = self._lib.DVDReadBlocks(self._file, sector, count, buffer)
        if read <= 0:
            raise EncodeError(_("Read error on the DVD (sector {sector}).").format(sector=sector))
        return buffer.raw[:read * SECTOR]


def _load_libdvdread() -> ctypes.CDLL:
    name = ctypes.util.find_library("dvdread")
    if name is None:
        raise EncodeError(_("libdvdread is missing: it is needed to read the subtitles of the DVD."))
    lib = ctypes.CDLL(name)
    lib.DVDOpen.restype, lib.DVDOpen.argtypes = ctypes.c_void_p, [ctypes.c_char_p]
    lib.DVDOpenFile.restype = ctypes.c_void_p
    lib.DVDOpenFile.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    lib.DVDReadBlocks.restype = ctypes.c_ssize_t
    lib.DVDReadBlocks.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_size_t, ctypes.c_char_p]
    lib.DVDCloseFile.argtypes = lib.DVDClose.argtypes = [ctypes.c_void_p]
    return lib
