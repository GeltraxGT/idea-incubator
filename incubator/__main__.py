"""Allow ``python3 -m incubator ...`` (the canonical CLI invocation)."""

from incubator.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
