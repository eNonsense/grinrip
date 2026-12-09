"""Grinrip tests: make the src/grinrip package importable.

GRINRIP_CODE: folder holding the grinrip package to test instead of src/, such
as /usr/share/grinrip once the Debian package is installed (tests/containers).
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, os.environ.get("GRINRIP_CODE") or str(Path(__file__).resolve().parent.parent / "src"))

FIXTURES = Path(__file__).resolve().parent / "fixtures"

# The tests check the English messages of the code, whatever the language of the
# system; tests/test_i18n.py checks the French translation.
from grinrip.i18n import use_language  # noqa: E402

use_language("C")
