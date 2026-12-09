"""Steps of the rip of a title: their share of the progress bar and their amount of work.

In order: one forced subtitle search per audio language without a flagged
track (forced_search.py), the encoding, the reading of the subtitles on the
DVD (if subtitles are kept). Each search and the reading count for 10 % of the
title's bar, the encoding for the rest. For the remaining time (estimate.py),
the searches and the reading go through the whole title on the DVD, the
encoding goes through the duration of the film.
Pure logic.
"""

from dataclasses import dataclass

from grinrip.disc.ifo import TitleLayout
from grinrip.encoding.estimate import ENCODE, READ, Step
from grinrip.encoding.jobs import RipJob
from grinrip.tracks.selection import TrackSelection
from grinrip.tracks.subtitles import needs_search

SEARCH_SHARE = 0.1
SUBTITLE_SHARE = 0.1


@dataclass(frozen=True)
class TitlePlan:
    searches: int
    subtitles: bool  # reading of the subtitles on the DVD
    read_bytes: float  # read on the DVD by each search and by the reading of the subtitles
    encode_seconds: float  # film seconds to encode

    @property
    def encode_step(self) -> int:
        return self.searches

    @property
    def subtitle_step(self) -> int:
        return self.searches + 1

    @property
    def steps(self) -> list[Step]:
        return ([Step(READ, self.read_bytes)] * self.searches + [Step(ENCODE, self.encode_seconds)]
                + ([Step(READ, self.read_bytes)] if self.subtitles else []))

    @property
    def shares(self) -> list[float]:
        encoding = 1 - SEARCH_SHARE * self.searches - (SUBTITLE_SHARE if self.subtitles else 0)
        return [SEARCH_SHARE] * self.searches + [encoding] + ([SUBTITLE_SHARE] if self.subtitles else [])

    def title_fraction(self, step: int, fraction: float) -> float:
        """Part of the title done (0 to 1) when step `step` is done at `fraction`."""
        shares = self.shares
        return sum(shares[:step]) + shares[step] * min(1.0, max(0.0, fraction))


def plan_title(job: RipJob, layout: TitleLayout, excerpt_seconds: int | None) -> TitlePlan:
    """Steps of the title; for an excerpt, the amounts are cut in proportion."""
    duration = job.title.duration_seconds or layout.duration
    part = min(1.0, excerpt_seconds / duration) if excerpt_seconds and duration else 1.0
    return TitlePlan(len(forced_languages(job.selection)), bool(job.selection.subtitles),
                     layout.size * part, duration * part)


def forced_languages(selection: TrackSelection) -> list[str]:
    """Languages whose forced subtitles are to be searched for, in the order of the audio tracks."""
    return [output.source.language for output in selection.subtitles if needs_search(output)]
