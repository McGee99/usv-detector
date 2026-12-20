"""Command-line interface package.

The console entry point is ``usv_detector.cli.main:main``. Register it in
``pyproject.toml`` as:

    [project.scripts]
    usv-detector = "usv_detector.cli.main:main"
"""

from usv_detector.cli.main import build_parser, main

__all__ = ["build_parser", "main"]
