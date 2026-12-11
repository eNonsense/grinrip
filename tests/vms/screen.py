"""Screenshots of a test VM, as PNG images (tests/vms/host.sh shot).

Usage: python3 screen.py VM OUTPUT.png

`virsh screenshot` gives a PPM image; it is converted here with the standard
library only, so that the test host needs nothing more than libvirt.
Uses LIBVIRT_DEFAULT_URI (libvirt session mode).
"""

from __future__ import annotations

import struct
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path


def ppm_size(ppm: bytes) -> tuple[int, int]:
    """Width and height of a binary PPM (P6) image."""
    fields, _ = _ppm_header(ppm)
    return fields[0], fields[1]


def _ppm_header(ppm: bytes) -> tuple[list[int], int]:
    """The width, height and maximum value of a P6 image, and where its pixels start."""
    if not ppm.startswith(b"P6"):
        raise ValueError("not a binary PPM image")
    fields: list[int] = []
    position = 2
    while len(fields) < 3:
        while ppm[position:position + 1].isspace():
            position += 1
        if ppm[position:position + 1] == b"#":  # comment up to the end of the line
            position = ppm.index(b"\n", position) + 1
            continue
        end = position
        while ppm[end:end + 1].isdigit():
            end += 1
        fields.append(int(ppm[position:end]))
        position = end
    return fields, position + 1  # a single whitespace byte before the pixels


def ppm_to_png(ppm: bytes) -> bytes:
    """The same image as PNG (8-bit RGB, no filter)."""
    (width, height, maximum), start = _ppm_header(ppm)
    if maximum != 255:
        raise ValueError("only 8-bit PPM images are supported")
    row = width * 3
    pixels = ppm[start:start + row * height]
    raw = b"".join(b"\x00" + pixels[y * row:(y + 1) * row] for y in range(height))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")


def capture(vm: str) -> bytes:
    """The screen of the VM, as PPM; a Shift press first wakes the screen up if it went to sleep."""
    subprocess.run(["virsh", "send-key", vm, "KEY_LEFTSHIFT"], capture_output=True)
    time.sleep(0.5)
    with tempfile.TemporaryDirectory() as folder:
        image = Path(folder) / "screen.ppm"
        result = subprocess.run(["virsh", "screenshot", vm, str(image)], capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip())
        return image.read_bytes()


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    vm, output = sys.argv[1], Path(sys.argv[2])
    try:
        ppm = capture(vm)
    except RuntimeError as error:
        print(f"{vm}: {error}", file=sys.stderr)
        return 1
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(ppm_to_png(ppm))
    width, height = ppm_size(ppm)
    print(f"{output} {width}x{height}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
