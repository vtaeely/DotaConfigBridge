from __future__ import annotations

import os
import re
from pathlib import Path

from app.constants import STEAM64_OFFSET
from app.models import SteamAccount


def _registry_candidates() -> list[Path]:
    if os.name != "nt":
        return []

    candidates: list[Path] = []
    try:
        import winreg
        locations = (
            (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath"),
        )
        for hive, key_name, value_name in locations:
            try:
                with winreg.OpenKey(hive, key_name) as key:
                    value, _ = winreg.QueryValueEx(key, value_name)
                    candidates.append(Path(value))
            except OSError:
                continue
    except ImportError:
        pass
    return candidates


def find_steam_path(preferred: str = "") -> Path | None:
    candidates: list[Path] = []
    if preferred:
        candidates.append(Path(preferred).expanduser())

    candidates.extend(_registry_candidates())

    for env_name in ("PROGRAMFILES(X86)", "PROGRAMFILES"):
        base = os.environ.get(env_name)
        if base:
            candidates.append(Path(base) / "Steam")

    candidates.extend(
        [
            Path.home() / ".steam" / "steam",
            Path.home() / ".local" / "share" / "Steam",
        ]
    )

    seen: set[str] = set()
    for candidate in candidates:
        normalized = str(candidate).lower()
        if normalized in seen:
            continue
        seen.add(normalized)
        if (candidate / "userdata").is_dir():
            return candidate.resolve()
    return None


def _extract_login_users(vdf_text: str) -> dict[int, dict[str, str]]:
    result: dict[int, dict[str, str]] = {}
    key_pattern = re.compile(r'"(\d{17})"\s*\{')
    field_pattern = re.compile(r'"([^"]+)"\s*"([^"]*)"')

    for match in key_pattern.finditer(vdf_text):
        steamid64 = int(match.group(1))
        start = match.end()
        depth = 1
        index = start
        while index < len(vdf_text) and depth:
            char = vdf_text[index]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
            index += 1

        block = vdf_text[start:index - 1]
        fields = {key.lower(): value for key, value in field_pattern.findall(block)}
        result[steamid64] = fields
    return result


def scan_accounts(steam_path: Path) -> list[SteamAccount]:
    userdata = steam_path / "userdata"
    if not userdata.is_dir():
        return []

    login_users: dict[int, dict[str, str]] = {}
    login_vdf = steam_path / "config" / "loginusers.vdf"
    try:
        login_users = _extract_login_users(login_vdf.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        pass

    accounts: list[SteamAccount] = []
    for entry in userdata.iterdir():
        if not entry.is_dir() or not entry.name.isdigit():
            continue
        account_id = int(entry.name)
        steamid64 = STEAM64_OFFSET + account_id
        fields = login_users.get(steamid64, {})
        accounts.append(
            SteamAccount(
                account_id=account_id,
                steamid64=steamid64,
                userdata_path=entry,
                account_name=fields.get("accountname", ""),
                persona_name=fields.get("personaname", ""),
                most_recent=fields.get("mostrecent", "0") == "1",
                timestamp=int(fields.get("timestamp", "0") or 0),
            )
        )

    accounts.sort(
        key=lambda item: (
            not item.most_recent,
            -item.timestamp,
            item.display_name.lower(),
            item.account_id,
        )
    )
    return accounts
