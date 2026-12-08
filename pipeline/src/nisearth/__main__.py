"""Module entrypoint for ``python -m nisearth``."""

import sys

from nisearth.cli import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
