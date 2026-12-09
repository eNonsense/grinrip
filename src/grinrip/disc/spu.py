"""Commands of a DVD subtitle unit (SPU): what grinrip needs to know before keeping it.

A unit starts with its size (2 bytes) and the offset of its first control
sequence (2 bytes), after the image. Each control sequence: delay (2 bytes),
offset of the next sequence (2 bytes, itself for the last one), commands, 0xFF.
Pure logic.
"""

from dataclasses import dataclass

FORCED_START = 0x00  # FSTA_DSP: start of display, even with subtitles turned off
SET_CONTRAST = 0x04  # SET_CONTR: transparency of the 4 colours
CHANGE_COLOURS = 0x07  # CHG_COLCON: colours and contrast changed by area
END = 0xFF
ARGUMENT_SIZES = {0x00: 0, 0x01: 0, 0x02: 0, 0x03: 2, 0x04: 2, 0x05: 6, 0x06: 4}
MAX_SEQUENCES = 64  # protection against a loop of sequences


@dataclass(frozen=True)
class Command:
    code: int
    arguments: bytes


def commands(unit: bytes) -> list[Command]:
    """All the commands of all the control sequences, in order; stops at the first unknown command."""
    found: list[Command] = []
    sequence = _u16(unit, 2)
    for _ in range(MAX_SEQUENCES):
        position = sequence + 4
        while position < len(unit) and unit[position] != END:
            code = unit[position]
            if code == CHANGE_COLOURS:
                size = _u16(unit, position + 1)
                found.append(Command(code, unit[position + 1:position + 1 + size]))
                position += 1 + size
            elif code in ARGUMENT_SIZES:
                size = ARGUMENT_SIZES[code]
                found.append(Command(code, unit[position + 1:position + 1 + size]))
                position += 1 + size
            else:
                return found
        following = _u16(unit, sequence + 2)
        if following == sequence or following + 4 > len(unit):
            break
        sequence = following
    return found


def is_forced(unit: bytes) -> bool:
    """The image is flagged as forced: the player shows it even with subtitles turned off."""
    return any(command.code == FORCED_START for command in commands(unit))


def is_empty(unit: bytes) -> bool:
    """Image entirely transparent (the DVD puts one at the start of each cell): nothing to show.

    Its contrast command sets the 4 colours transparent, and no command changes it by area.
    """
    found = commands(unit)
    contrasts = [command for command in found if command.code == SET_CONTRAST]
    changes = [command for command in found if command.code == CHANGE_COLOURS]
    return bool(contrasts) and not changes and all(command.arguments == b"\x00\x00" for command in contrasts)


def _u16(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset:offset + 2], "big")
