"""Grinrip tests: make the src/grinrip package importable."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

FIXTURES = Path(__file__).resolve().parent / "fixtures"

# The tests check the English messages of the code, whatever the language of the
# system; tests/test_i18n.py checks the French translation.
from grinrip.i18n import use_language  # noqa: E402

use_language("C")
