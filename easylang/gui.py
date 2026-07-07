from __future__ import annotations

import os
import sys


if __package__ in (None, ""):
    package_dir = os.path.dirname(os.path.abspath(__file__))
    project_dir = os.path.dirname(package_dir)
    for entry in list(sys.path):
        try:
            if os.path.abspath(entry or ".") == package_dir:
                sys.path.remove(entry)
        except OSError:
            pass
    sys.path.insert(0, project_dir)


if __package__ in (None, ""):
    from easylang.gui_app import EasyGuiApp, launch_gui
else:
    from .gui_app import EasyGuiApp, launch_gui


__all__ = ["EasyGuiApp", "launch_gui"]


if __name__ == "__main__":
    raise SystemExit(launch_gui())

