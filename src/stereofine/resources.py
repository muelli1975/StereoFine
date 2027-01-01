from __future__ import annotations

import sys
from pathlib import Path


def source_root() -> Path:
    return Path(__file__).resolve().parents[2]


def bundle_root() -> Path:
    """Read-only resource root for source runs and PyInstaller builds."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return source_root()


def writable_app_root() -> Path:
    """Portable writable root: next to the executable, or project root in source runs."""
    if getattr(sys, "frozen", False):
        folder = Path(sys.executable).resolve().parent
        if sys.platform == 'darwin' and folder.name == 'MacOS' and folder.parents[1].suffix == '.app':
            return folder.parents[2]
        return folder
    return source_root()


def asset_path(name: str) -> Path:
    return bundle_root() / "assets" / name


def start_image_bytes() -> bytes:
    if getattr(sys, 'frozen', False):
        from _stereofine_start_image import JPEG_DATA

        return JPEG_DATA
    return asset_path('stereofine.jpg').read_bytes()


def tool_path(name: str) -> Path:
    # In onedir builds tools are intentionally visible next to the executable.
    base = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else source_root()
    frozen_visible = base / "tools" / name
    if frozen_visible.exists():
        return frozen_visible
    return bundle_root() / "tools" / name


def settings_path() -> Path:
    return writable_app_root() / "settings.json"
