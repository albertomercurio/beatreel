"""Dove stanno le cose, sia in sviluppo sia nel programma installato."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from platformdirs import user_data_dir, user_videos_dir

FROZEN = getattr(sys, "frozen", False)
ASSETS = Path(__file__).parent / "assets"
UI = Path(__file__).parent / "ui"


def data_dir() -> Path:
    path = Path(os.environ.get("BEATREEL_DATA") or user_data_dir("Beatreel", appauthor=False))
    path.mkdir(parents=True, exist_ok=True)
    return path


def default_output_dir() -> Path:
    return Path(os.environ.get("BEATREEL_OUTPUT") or Path(user_videos_dir()) / "Beatreel")


def bundled_binary(name: str) -> Path | None:
    """Un eseguibile accanto a Python (sviluppo) o dentro il programma installato."""
    if os.name == "nt":
        name += ".exe"
    base = Path(getattr(sys, "_MEIPASS", "")) / "bin" if FROZEN else Path(sys.executable).parent
    return base / name if (base / name).exists() else None
