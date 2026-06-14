#!/usr/bin/env python3
"""Launch script used both for `python run.py` and as the PyInstaller entry point.

Kept at the top of ``gui/`` so that PyInstaller adds this directory to the import
path and can discover the ``markitdown_gui`` package.
"""

import multiprocessing
import sys

from markitdown_gui.__main__ import main

if __name__ == "__main__":
    # Required so PyInstaller-frozen apps that spawn helper processes behave.
    multiprocessing.freeze_support()
    sys.exit(main())
