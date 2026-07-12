from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from pathlib import Path

from app.constants import SETTINGS_PATH


@dataclass(slots=True)
class AppSettings:
    steam_path: str = ""
    api_key: str = ""


class SettingsService:
    def __init__(self, path: Path = SETTINGS_PATH) -> None:
        self.path = path

    def load(self) -> AppSettings:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return AppSettings(
                steam_path=str(data.get("steam_path", "")),
                api_key=str(data.get("api_key", "")),
            )
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return AppSettings()

    def save(self, settings: AppSettings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(asdict(settings), ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(self.path)
