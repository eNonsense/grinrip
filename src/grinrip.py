#!/usr/bin/env python3
"""Point d'entrée de grinrip : python3 src/grinrip.py <commande>."""

import sys

from grinrip.cli import main

if __name__ == "__main__":
    sys.exit(main())
