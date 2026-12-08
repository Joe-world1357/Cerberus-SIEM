"""Module entry point: ``python -m cerberus`` and the ``cerberus`` console script."""

from __future__ import annotations

import sys
from collections.abc import Sequence


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv if argv is None else argv)
    if len(arguments) > 1 and arguments[1] == "dev-seed":
        from .dev_seed import main as seed_main

        return seed_main(arguments[2:])

    from .bootstrap import build_container
    from .ui.app import main as run_app

    return run_app(arguments, container_factory=build_container)


if __name__ == "__main__":
    sys.exit(main())
