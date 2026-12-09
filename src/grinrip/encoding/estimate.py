"""Remaining time of the encodings, step by step: the steps of a title do not go at the same pace.

The steps of each title: the forced subtitle searches and the reading of the
subtitles read the whole title on the DVD (their duration: the size of the
title divided by the read speed of the drive); the encoding goes at the speed
of the computer (film seconds encoded per second). Each speed is measured
during the steps of its kind and applied to the steps still to come; the
read speed has a default value until it is measured, the encoding speed is
unknown until the first encoding has started.
Pure logic: the time is passed by the caller.
"""

from dataclasses import dataclass

READ = "read"
ENCODE = "encode"
DEFAULT_READ_SPEED = 9_000_000.0  # bytes per second, measured on a DVD drive (8.8 MB/s)
MIN_MEASURE_SECONDS = 10.0  # a speed measured over less time is not reliable


@dataclass(frozen=True)
class Step:
    kind: str  # READ or ENCODE
    amount: float  # bytes to read, or film seconds to encode


class RemainingTime:
    """Steps of all the titles, in order; `start` then `remaining` as they go along."""

    def __init__(self, steps: list[Step]) -> None:
        self._steps = steps
        self._speeds: dict[str, float] = {READ: DEFAULT_READ_SPEED}
        self._current = 0
        self._measure: tuple[float, float] | None = None  # (time, fraction) of the first progress of the step

    def start(self, step: int) -> None:
        """Step `step` (index in the list) begins."""
        self._current = step
        self._measure = None

    def remaining(self, fraction: float, now: float) -> float | None:
        """Seconds left, the current step being done at `fraction` (0 to 1); None if not yet known."""
        self._measure_speed(fraction, now)
        step = self._steps[self._current]
        left = [(step, 1 - fraction)] + [(later, 1.0) for later in self._steps[self._current + 1:]]
        seconds = 0.0
        for item, share in left:
            speed = self._speeds.get(item.kind)
            if speed is None:
                return None
            seconds += item.amount * share / speed
        return seconds

    def _measure_speed(self, fraction: float, now: float) -> None:
        if self._measure is None:
            self._measure = (now, fraction)
            return
        started, first_fraction = self._measure
        elapsed, done = now - started, fraction - first_fraction
        if elapsed >= MIN_MEASURE_SECONDS and done > 0:
            step = self._steps[self._current]
            self._speeds[step.kind] = step.amount * done / elapsed
