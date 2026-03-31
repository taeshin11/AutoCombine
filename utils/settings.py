"""User settings persistence (stored in user's app data)."""

import json
from pathlib import Path

_SETTINGS_DIR = Path.home() / ".kidsclip_autoeditor"
_SETTINGS_FILE = _SETTINGS_DIR / "settings.json"


def _ensure_dir():
    _SETTINGS_DIR.mkdir(parents=True, exist_ok=True)


def load_settings() -> dict:
    """Load saved settings."""
    try:
        if _SETTINGS_FILE.exists():
            return json.loads(_SETTINGS_FILE.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def save_settings(data: dict):
    """Save settings to disk."""
    _ensure_dir()
    existing = load_settings()
    existing.update(data)
    _SETTINGS_FILE.write_text(
        json.dumps(existing, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def get_setting(key: str, default=None):
    """Get a single setting value."""
    return load_settings().get(key, default)


def set_setting(key: str, value):
    """Set a single setting value."""
    save_settings({key: value})
