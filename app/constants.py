from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "Dota Config Bridge"
APP_VERSION = "0.1.0"
DOTA_APP_ID = "570"
STEAM64_OFFSET = 76561197960265728


def app_data_dir() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home()))
        path = base / "DotaConfigBridge"
    else:
        path = Path.home() / ".dota-config-bridge"
    path.mkdir(parents=True, exist_ok=True)
    return path


SETTINGS_PATH = app_data_dir() / "settings.json"
