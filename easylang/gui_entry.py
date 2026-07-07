from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):
    package_dir = Path(__file__).resolve().parent
    project_dir = package_dir.parent
    sys.path.insert(0, str(project_dir))
    from easylang.app_logging import configure_logging, log_exception
    from easylang.gui import launch_gui
else:
    from .app_logging import configure_logging, log_exception
    from .gui import launch_gui


def main() -> int:
    configure_logging()
    try:
        return launch_gui()
    except Exception as error:
        log_exception("Unexpected GUI error: %s", error)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
