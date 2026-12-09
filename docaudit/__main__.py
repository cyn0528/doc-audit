"""Allow ``python -m docaudit``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())