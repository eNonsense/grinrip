"""Frames of the animated disc of the preparation window: the Grinrip icon, its green reflection turning.

Pure logic, without GTK: each frame is the SVG of the icon, its reflection rotated
around the centre of the disc; the face, drawn above it, stays upright.
preparation_window.py turns them into images.
"""

import re
from pathlib import Path

ICON_PATH = Path(__file__).with_name("grinrip.svg")
FRAME_COUNT = 24  # one turn
DISC_CENTRE = (256, 290)
REFLECTION = re.compile(r'<path (d="[^"]*") style="fill: #7BD88F; opacity: [0-9.]+">')


def frame_svg(icon: str, angle: float) -> str:
    """The icon with its reflection rotated by `angle` degrees (and a little brighter, to be seen)."""
    x, y = DISC_CENTRE
    turned = rf'<path \1 transform="rotate({angle:g} {x} {y})" style="fill: #7BD88F; opacity: 0.6">'
    frame, count = REFLECTION.subn(turned, icon)
    if count != 1:
        raise ValueError("reflection of the disc not found in the icon")
    return frame


def frames(icon: str | None = None) -> list[str]:
    """The SVG of each frame of one turn, in order."""
    icon = ICON_PATH.read_text(encoding="utf-8") if icon is None else icon
    return [frame_svg(icon, index * 360 / FRAME_COUNT) for index in range(FRAME_COUNT)]
