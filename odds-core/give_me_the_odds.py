"""Entry script for a single-file `give-me-the-odds` binary built with PyInstaller (see README).

Not needed otherwise: `pip install` already provides the `give-me-the-odds` command. PyInstaller cannot
start from `src/odds_core/cli.py` directly, since its relative imports need the package.
"""

from odds_core.cli import main

raise SystemExit(main())
