"""Mouse and keyboard of a test VM, through QEMU's monitor (tests/vms/host.sh).

Usage:
  python3 control.py click VM X Y [left|right|middle] [double]
  python3 control.py move VM X Y
  python3 control.py scroll VM X Y up|down [COUNT]
  python3 control.py key VM COMBO...     e.g. ctrl-alt-t, ret, esc, alt-f4 (QEMU qcodes)
  python3 control.py type VM TEXT        typed on the VM's French AZERTY keyboard

X and Y are pixels of the screenshot (screen.py): the VM's absolute pointer
(USB tablet) is placed there. Uses LIBVIRT_DEFAULT_URI (libvirt session mode).
"""

from __future__ import annotations

import json
import subprocess
import sys
import time

from azerty import keys_for
from screen import capture, image_size

AXIS_MAX = 0x7FFF  # range of QEMU's absolute axes


def monitor(vm: str, command: str, **arguments: object) -> None:
    message = json.dumps({"execute": command, "arguments": arguments})
    result = subprocess.run(["virsh", "qemu-monitor-command", vm, message], capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip())


def events(vm: str, *items: dict) -> None:
    monitor(vm, "input-send-event", events=list(items))


def place(vm: str, x: int, y: int) -> None:
    """Moves the pointer to the pixel (x, y) of the current screen."""
    width, height = image_size(capture(vm))
    if not (0 <= x < width and 0 <= y < height):
        raise RuntimeError(f"({x}, {y}) is outside the screen ({width}x{height})")
    events(vm,
           {"type": "abs", "data": {"axis": "x", "value": x * AXIS_MAX // max(width - 1, 1)}},
           {"type": "abs", "data": {"axis": "y", "value": y * AXIS_MAX // max(height - 1, 1)}})


def press(vm: str, button: str) -> None:
    for down in (True, False):
        events(vm, {"type": "btn", "data": {"down": down, "button": button}})
        time.sleep(0.05)


def click(vm: str, x: int, y: int, button: str = "left", double: bool = False) -> None:
    place(vm, x, y)
    time.sleep(0.1)
    for _ in range(2 if double else 1):
        press(vm, button)


def scroll(vm: str, x: int, y: int, direction: str, count: int = 1) -> None:
    place(vm, x, y)
    for _ in range(count):
        press(vm, "wheel-up" if direction == "up" else "wheel-down")


def key(vm: str, combo: list[str]) -> None:
    monitor(vm, "send-key", keys=[{"type": "qcode", "data": name} for name in combo])
    time.sleep(0.05)


def type_text(vm: str, text: str) -> None:
    combos = [keys_for(character) for character in text]  # all checked before the first key
    for combo in combos:
        key(vm, combo)


def main() -> int:
    arguments = sys.argv[1:]
    if len(arguments) < 3:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    action, vm, rest = arguments[0], arguments[1], arguments[2:]
    try:
        if action == "click":
            click(vm, int(rest[0]), int(rest[1]), rest[2] if len(rest) > 2 else "left", "double" in rest[3:])
        elif action == "move":
            place(vm, int(rest[0]), int(rest[1]))
        elif action == "scroll":
            scroll(vm, int(rest[0]), int(rest[1]), rest[2], int(rest[3]) if len(rest) > 3 else 1)
        elif action == "key":
            for combo in rest:
                key(vm, combo.split("-"))
        elif action == "type":
            type_text(vm, " ".join(rest))
        else:
            print(f"unknown action: {action}", file=sys.stderr)
            return 2
    except (RuntimeError, ValueError, IndexError) as error:
        print(f"{vm}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
