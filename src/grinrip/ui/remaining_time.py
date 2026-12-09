"""Remaining time shown in the progress window, estimated from the speed observed so far.

Pure logic, without GTK: progress_window.py shows the text.
"""

from grinrip.i18n import _


def remaining_text(started: float, now: float, first_percent: float, percent: float) -> str:
    """Remaining time estimate, from the speed observed since the first percentage received."""
    if percent - first_percent < 1 or now - started < 10:
        return _("Time left: estimating…")
    return format_remaining((now - started) * (100 - percent) / (percent - first_percent))


def format_remaining(seconds: float) -> str:
    """"Time left: 1 h 05 min", rounded to the minute."""
    hours, minutes = divmod(round(seconds / 60), 60)
    if hours:
        return _("Time left: {hours} h {minutes:02d} min").format(hours=hours, minutes=minutes)
    if minutes:
        return _("Time left: {minutes} min").format(minutes=minutes)
    return _("Time left: less than a minute")
