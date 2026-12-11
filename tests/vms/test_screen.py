"""Tests of screen.py: PPM screenshots converted to PNG."""

import struct
import unittest
import zlib

from tests.vms.screen import as_png, image_size, ppm_size, ppm_to_png

# 2x2 image: red, green / blue, white, with a comment in the header
PPM = b"P6\n# virsh\n2 2\n255\n" + bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 255, 255, 255])


def png_chunks(png: bytes) -> dict[bytes, bytes]:
    chunks, position = {}, 8
    while position < len(png):
        (length,) = struct.unpack(">I", png[position:position + 4])
        kind = png[position + 4:position + 8]
        data = png[position + 8:position + 8 + length]
        (crc,) = struct.unpack(">I", png[position + 8 + length:position + 12 + length])
        assert crc == zlib.crc32(kind + data), kind
        chunks[kind] = data
        position += 12 + length
    return chunks


class PpmToPngTest(unittest.TestCase):
    def test_size_read_from_the_header(self) -> None:
        self.assertEqual(ppm_size(PPM), (2, 2))

    def test_png_holds_the_same_pixels(self) -> None:
        png = ppm_to_png(PPM)
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        chunks = png_chunks(png)
        self.assertEqual(struct.unpack(">IIBBBBB", chunks[b"IHDR"]), (2, 2, 8, 2, 0, 0, 0))
        rows = zlib.decompress(chunks[b"IDAT"])
        self.assertEqual(rows, b"\x00" + PPM[-12:-6] + b"\x00" + PPM[-6:])
        self.assertIn(b"IEND", chunks)

    def test_other_formats_refused(self) -> None:
        with self.assertRaises(ValueError):
            ppm_to_png(b"P3\n1 1\n255\n0 0 0\n")
        with self.assertRaises(ValueError):
            ppm_to_png(b"P6\n1 1\n65535\n" + bytes(6))



class PngTest(unittest.TestCase):
    """libvirt 10 gives a PNG already."""

    def test_png_kept_with_its_size(self) -> None:
        png = ppm_to_png(PPM)
        self.assertEqual(as_png(png), png)
        self.assertEqual(image_size(png), (2, 2))

    def test_ppm_converted(self) -> None:
        self.assertEqual(as_png(PPM), ppm_to_png(PPM))
        self.assertEqual(image_size(PPM), (2, 2))

if __name__ == "__main__":
    unittest.main()
