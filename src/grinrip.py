#!/usr/bin/env python3
"""Grinrip entry point: python3 src/grinrip.py <command>."""

import sys

from grinrip.cli import main

if __name__ == "__main__":
    sys.exit(main())
