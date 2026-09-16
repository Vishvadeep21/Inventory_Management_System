"""Application configuration — works in dev and as a frozen Windows .exe."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path


def is_frozen() -> bool:
    """True when running from PyInstaller (or similar) bundle."""
    return bool(getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"))


def resource_root() -> Path:
    """
    Read-only assets (templates, static, seed Excel).
    Dev: project root. Frozen: PyInstaller extract folder (_MEIPASS).
    """
    if is_frozen():
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent


def writable_root() -> Path:
    """
    Writable app home (database, settings, exports, user Excel copy).
    Dev: project root. Frozen: folder containing the .exe (portable).
    """
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


# Bundled assets
RESOURCE_DIR = resource_root()
APP_PACKAGE_DIR = RESOURCE_DIR / "app"
if not APP_PACKAGE_DIR.exists():
    # Dev layout: config lives inside app/
    APP_PACKAGE_DIR = Path(__file__).resolve().parent

STATIC_DIR = APP_PACKAGE_DIR / "static"
TEMPLATES_DIR = APP_PACKAGE_DIR / "templates"

# Portable writable paths (next to .exe when packaged)
BASE_DIR = writable_root()
DATA_DIR = BASE_DIR / "data"
DATABASE_PATH = DATA_DIR / "peiro_atelier.db"
DATABASE_URL = f"sqlite:///{DATABASE_PATH}"

# Seed catalog Excel (copied next to exe on first run if missing)
EXCEL_NAME = "Footwear_Barcode_Data.xlsx"
EXCEL_PATH = BASE_DIR / EXCEL_NAME

# App metadata
APP_NAME = "Peiro Atelier"
APP_TAGLINE = "Inventory Management"
LOW_STOCK_THRESHOLD = 3
HOST = "127.0.0.1"  # local app; change to 0.0.0.0 later for LAN multi-device
PORT = 8000


def ensure_runtime_files() -> None:
    """
    Create data folder and seed Excel for a fresh install.
    Safe to call every startup.
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    if EXCEL_PATH.exists():
        return

    candidates = [
        RESOURCE_DIR / EXCEL_NAME,
        RESOURCE_DIR / "data" / EXCEL_NAME,
        Path(__file__).resolve().parent.parent / EXCEL_NAME,
    ]
    for src in candidates:
        if src.exists():
            try:
                shutil.copy2(src, EXCEL_PATH)
                print(f"[Peiro Atelier] Seed catalog copied → {EXCEL_PATH}")
                return
            except OSError as exc:
                print(f"[Peiro Atelier] Could not copy seed Excel: {exc}")
                return
    print(
        f"[Peiro Atelier] Warning: {EXCEL_NAME} not found. "
        "Place it next to the app if the catalog is empty."
    )
