"""Tests of the animated disc of the preparation window (disc_animation.py, preparation_window.py)."""

import unittest
import xml.etree.ElementTree as ElementTree

from grinrip.ui import disc_animation, preparation_window


class DiscAnimationTest(unittest.TestCase):
    def test_one_turn_of_the_reflection(self) -> None:
        frames = disc_animation.frames()
        self.assertEqual(len(frames), disc_animation.FRAME_COUNT)
        self.assertEqual(len(set(frames)), len(frames))
        self.assertIn('transform="rotate(0 256 290)"', frames[0])
        self.assertIn('transform="rotate(90 256 290)"', frames[6])
        for frame in frames:
            ElementTree.fromstring(frame)  # valid SVG

    def test_only_the_reflection_turns(self) -> None:
        icon = disc_animation.ICON_PATH.read_text(encoding="utf-8")
        frame = disc_animation.frame_svg(icon, 45)
        self.assertEqual(frame.count("transform="), 1)
        self.assertEqual(len(frame.splitlines()), len(icon.splitlines()))

    def test_icon_without_reflection(self) -> None:
        with self.assertRaises(ValueError):
            disc_animation.frame_svg("<svg></svg>", 0)

    def test_frames_are_drawn(self) -> None:
        images = preparation_window.disc_images()
        self.assertEqual(len(images), disc_animation.FRAME_COUNT)
        self.assertEqual((images[0].get_width(), images[0].get_height()), (preparation_window.DISC_SIZE,) * 2)


if __name__ == "__main__":
    unittest.main()
