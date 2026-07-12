from __future__ import annotations

import re
from urllib.parse import unquote, urlparse

from app.constants import STEAM64_OFFSET
from app.models import SteamIdentity

STEAM_ID2_RE = re.compile(r"^STEAM_([0-5]):([01]):(\d+)$", re.IGNORECASE)
STEAM_ID3_RE = re.compile(r"^\[?U:([0-5]):(\d+)\]?$", re.IGNORECASE)
NUMERIC_RE = re.compile(r"^\d+$")
VANITY_RE = re.compile(r"^[A-Za-z0-9_-]{2,64}$")


class SteamIdError(ValueError):
    pass


def from_steamid64(value: int, original: str | None = None, kind: str = "steamid64") -> SteamIdentity:
    account_id = value - STEAM64_OFFSET
    if account_id < 0 or account_id > 0xFFFFFFFF:
        raise SteamIdError("Число не похоже на корректный SteamID64.")

    y = account_id % 2
    z = account_id // 2
    return SteamIdentity(
        original=original or str(value),
        steamid64=value,
        account_id=account_id,
        steamid2=f"STEAM_0:{y}:{z}",
        steamid3=f"[U:1:{account_id}]",
        kind=kind,
    )


def from_account_id(account_id: int, original: str | None = None, kind: str = "accountid") -> SteamIdentity:
    if account_id < 0 or account_id > 0xFFFFFFFF:
        raise SteamIdError("AccountID должен помещаться в 32 бита.")
    return from_steamid64(STEAM64_OFFSET + account_id, original=original or str(account_id), kind=kind)


def parse_steam_input(raw_value: str) -> SteamIdentity:
    value = raw_value.strip()
    if not value:
        raise SteamIdError("Введите SteamID, AccountID или ссылку на профиль.")

    if "steamcommunity.com" in value.lower():
        parsed = urlparse(value if "://" in value else f"https://{value}")
        parts = [unquote(part) for part in parsed.path.split("/") if part]
        if len(parts) >= 2 and parts[0].lower() == "profiles" and NUMERIC_RE.fullmatch(parts[1]):
            return from_steamid64(int(parts[1]), original=value, kind="profile_url")
        if len(parts) >= 2 and parts[0].lower() == "id":
            vanity = parts[1]
            if not VANITY_RE.fullmatch(vanity):
                raise SteamIdError("Некорректный пользовательский адрес Steam.")
            return SteamIdentity(
                original=value,
                steamid64=None,
                account_id=None,
                steamid2=None,
                steamid3=None,
                kind="vanity_url",
                vanity=vanity,
            )
        raise SteamIdError("Ссылка Steam распознана, но формат профиля не поддерживается.")

    match = STEAM_ID2_RE.fullmatch(value)
    if match:
        _, y_text, z_text = match.groups()
        account_id = int(z_text) * 2 + int(y_text)
        return from_account_id(account_id, original=value, kind="steamid2")

    match = STEAM_ID3_RE.fullmatch(value)
    if match:
        universe, account_text = match.groups()
        if int(universe) not in (0, 1):
            raise SteamIdError("Поддерживаются обычные пользовательские SteamID3.")
        return from_account_id(int(account_text), original=value, kind="steamid3")

    if NUMERIC_RE.fullmatch(value):
        number = int(value)
        if len(value) >= 16:
            return from_steamid64(number, original=value, kind="steamid64")
        return from_account_id(number, original=value, kind="accountid")

    if VANITY_RE.fullmatch(value):
        return SteamIdentity(
            original=value,
            steamid64=None,
            account_id=None,
            steamid2=None,
            steamid3=None,
            kind="vanity",
            vanity=value,
        )

    raise SteamIdError(
        "Не удалось распознать значение. Поддерживаются SteamID64, SteamID2, "
        "SteamID3, AccountID и ссылки steamcommunity.com."
    )
