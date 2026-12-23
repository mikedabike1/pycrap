"""Allow running pycrap via `python -m pycrap`."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
