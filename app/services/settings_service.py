"""Persistent app settings (JSON file in data/)."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from app.config import DATA_DIR

SETTINGS_PATH = DATA_DIR / "settings.json"

DEFAULT_SETTINGS: dict[str, Any] = {
    "low_stock_threshold": 3,
    "access_lock_enabled": False,
    "access_pin": "",  # plain PIN for factory LAN use (not bank-grade security)
    "default_page": "dashboard",
}


def _ensure_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def load_settings() -> dict[str, Any]:
    """Load settings; create file with defaults if missing."""
    _ensure_dir()
    if not SETTINGS_PATH.exists():
        save_settings(DEFAULT_SETTINGS)
        return deepcopy(DEFAULT_SETTINGS)
    try:
        raw = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return deepcopy(DEFAULT_SETTINGS)
    merged = deepcopy(DEFAULT_SETTINGS)
    merged.update({k: v for k, v in raw.items() if k in DEFAULT_SETTINGS})
    # Coerce types
    try:
        merged["low_stock_threshold"] = max(1, min(100, int(merged["low_stock_threshold"])))
    except (TypeError, ValueError):
        merged["low_stock_threshold"] = 3
    merged["access_lock_enabled"] = bool(merged.get("access_lock_enabled"))
    merged["access_pin"] = str(merged.get("access_pin") or "")
    return merged


def save_settings(data: dict[str, Any]) -> dict[str, Any]:
    """Validate and write settings."""
    _ensure_dir()
    current = load_settings() if SETTINGS_PATH.exists() else deepcopy(DEFAULT_SETTINGS)
    updated = deepcopy(current)
    if "low_stock_threshold" in data and data["low_stock_threshold"] is not None:
        updated["low_stock_threshold"] = max(1, min(100, int(data["low_stock_threshold"])))
    if "access_lock_enabled" in data and data["access_lock_enabled"] is not None:
        updated["access_lock_enabled"] = bool(data["access_lock_enabled"])
    if "access_pin" in data and data["access_pin"] is not None:
        pin = str(data["access_pin"]).strip()
        # Empty pin keeps previous unless explicitly clearing with ""
        updated["access_pin"] = pin
    if "default_page" in data and data["default_page"]:
        updated["default_page"] = str(data["default_page"])
    SETTINGS_PATH.write_text(json.dumps(updated, indent=2), encoding="utf-8")
    return updated


def get_low_stock_threshold() -> int:
    return int(load_settings().get("low_stock_threshold") or 3)


def public_settings() -> dict[str, Any]:
    """Settings safe to send to the browser (no raw PIN)."""
    s = load_settings()
    return {
        "low_stock_threshold": s["low_stock_threshold"],
        "access_lock_enabled": s["access_lock_enabled"],
        "has_pin": bool(s.get("access_pin")),
        "default_page": s.get("default_page") or "dashboard",
    }


def verify_pin(pin: str) -> bool:
    s = load_settings()
    if not s.get("access_lock_enabled"):
        return True
    stored = str(s.get("access_pin") or "")
    if not stored:
        return True
    return str(pin or "").strip() == stored
