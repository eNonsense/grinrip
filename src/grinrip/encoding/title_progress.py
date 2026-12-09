"""Progress of one title in the window shared by all the titles: bar, step in progress, remaining time."""

from grinrip.encoding.estimate import ENCODE, RemainingTime
from grinrip.encoding.steps import TitlePlan
from grinrip.i18n import N_, _
from grinrip.services import Clock, Progress
from grinrip.ui.remaining_time import format_remaining

WAITING_FOR_ENCODING = N_("Time left: calculated as soon as encoding starts")
ESTIMATING = N_("Time left: estimating…")


class TitleProgress:
    """Title `done` (counted from 0) of `count`; its steps are numbered from `first_step` in `estimate`."""

    def __init__(self, window: Progress, estimate: RemainingTime, clock: Clock, plan: TitlePlan,
                 first_step: int, done: int, count: int) -> None:
        self._window, self._estimate, self._clock, self._plan = window, estimate, clock, plan
        self._first_step, self._done, self._count = first_step, done, count
        self._step: int | None = None

    def show(self, step: int, fraction: float, text: str) -> bool:
        """Step `step` of the title is done at `fraction` (0 to 1); return False if the user cancelled."""
        if step != self._step:
            self._estimate.start(self._first_step + step)
            self._step = step
        self._window.update((self._done + self._plan.title_fraction(step, fraction)) / self._count * 100, text)
        self._window.show_remaining(self._remaining_text(step, fraction))
        return not self._window.cancelled

    def _remaining_text(self, step: int, fraction: float) -> str:
        seconds = self._estimate.remaining(fraction, self._clock())
        if seconds is not None:
            return format_remaining(seconds)
        return _(ESTIMATING) if self._plan.steps[step].kind == ENCODE else _(WAITING_FOR_ENCODING)
