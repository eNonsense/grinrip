"""Hidden demo-ui command: shows each dialog to test them by hand."""

import time

from grinrip.i18n import _
from grinrip.ui import interaction


def run_demo(timeout: int = 30) -> int:
    print(_("1/4 Preparation over 9 s (the Ignore button must close it)…"))
    with interaction.PreparationWindow(_("Preparing the DVD {disc}…").format(disc="DVD_DE_DEMONSTRATION")) as window:
        for step in (_("Reading the DVD…"), _("Checking the network disk…"), _("Searching for the film on TMDb…")):
            window.show_step(step)
            for _tick in range(30):
                if window.cancelled:
                    break
                time.sleep(0.1)
        print(_("    → ignored: a real rip would stop here, without the question") if window.cancelled else _("    → finished"))

    print(_("2/4 Question (answer Yes, No, or wait {timeout} s)…").format(timeout=timeout))
    name = interaction.ask_rip("DVD_DE_DEMONSTRATION", _("Demonstration film (2024)"), timeout, episodes=2)
    print(_("    → rip accepted: {name}").format(name=name) if name else _("    → rip refused"))

    print(_("3/4 Progress over 10 s (the Cancel button must interrupt it)…"))
    with interaction.ProgressWindow(_("Encoding <DVD & DEMO>")) as window:
        for percent in range(0, 101, 2):
            if window.cancelled:
                print(_("    → cancelled by the user"))
                break
            window.update(percent, _("Encoding: {percent}% <test & escaping>").format(percent=percent))
            time.sleep(0.2)
        else:
            print(_("    → finished"))

    print(_("4/4 Error message…"))
    interaction.show_error(_("This is a demonstration error.\nThe DVD would have been ejected."))
    print(_("    → closed"))
    return 0
