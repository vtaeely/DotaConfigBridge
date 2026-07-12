from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class SteamIdentity:
    original: str
    steamid64: int | None
    account_id: int | None
    steamid2: str | None
    steamid3: str | None
    kind: str
    vanity: str | None = None


@dataclass(slots=True)
class SteamAccount:
    account_id: int
    steamid64: int
    userdata_path: Path
    account_name: str = ""
    persona_name: str = ""
    most_recent: bool = False
    timestamp: int = 0

    @property
    def display_name(self) -> str:
        return self.persona_name or self.account_name or f"AccountID {self.account_id}"

    @property
    def dota_root(self) -> Path:
        return self.userdata_path / "570"

    @property
    def remote_path(self) -> Path:
        return self.dota_root / "remote"

    @property
    def local_cfg_path(self) -> Path:
        return self.dota_root / "local" / "cfg"


@dataclass(slots=True)
class ProfileInfo:
    identity: SteamIdentity
    personaname: str
    profile_url: str
    avatar_url: str = ""
    avatar_bytes: bytes | None = None
    online_state: str = ""
    visibility: str = ""
    real_name: str = ""
    country_code: str = ""
    member_since: str = ""
