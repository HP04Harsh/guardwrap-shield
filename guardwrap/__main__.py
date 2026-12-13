"""Allow running `python -m guardwrap`."""

from guardwrap.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
