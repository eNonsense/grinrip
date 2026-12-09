"""HandBrakeCLI scan that the user can interrupt ("Ignore" in the preparation window).

The scan of a protected DVD can take a minute or more: rather than wait for its
end, the command is checked every half second and stopped as soon as the
preparation is cancelled.
"""

import subprocess
from collections.abc import Callable

CHECK_INTERVAL = 0.5  # seconds between two checks of the cancellation

# Runs a scan command → (exit code, standard output); stops it if `cancelled()` becomes true.
ScanRunner = Callable[[list[str], Callable[[], bool]], tuple[int, str]]


class ScanCancelled(Exception):
    """The user stopped the preparation of the DVD during the scan."""


def never() -> bool:
    """Cancellation check of a scan that nothing can stop."""
    return False


def run_until_cancelled(args: list[str], cancelled: Callable[[], bool]) -> tuple[int, str]:
    """Run the command; raise ScanCancelled (after stopping it) as soon as `cancelled()` is true."""
    process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    while True:
        try:
            output = process.communicate(timeout=CHECK_INTERVAL)[0]
            return process.returncode, output
        except subprocess.TimeoutExpired:
            if cancelled():
                process.terminate()
                process.communicate()
                raise ScanCancelled() from None
