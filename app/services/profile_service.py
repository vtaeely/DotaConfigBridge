from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from app.models import ProfileInfo, SteamIdentity
from app.services.steam_id import from_steamid64

USER_AGENT = "DotaConfigBridge/0.1 (+desktop Steam profile resolver)"


class ProfileLookupError(RuntimeError):
    pass


class ProfileService:
    def __init__(self, api_key: str = "", timeout: float = 10.0) -> None:
        self.api_key = api_key.strip()
        self.timeout = timeout

    def lookup(self, identity: SteamIdentity) -> ProfileInfo:
        if self.api_key:
            try:
                resolved = self._lookup_official(identity)
                resolved.avatar_bytes = self._download_avatar(resolved.avatar_url)
                return resolved
            except ProfileLookupError:
                # Резервный вариант нужен, если ключ отозван или API временно недоступен.
                pass

        resolved = self._lookup_community_xml(identity)
        resolved.avatar_bytes = self._download_avatar(resolved.avatar_url)
        return resolved

    def _request_bytes(self, url: str) -> bytes:
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json, application/xml, text/xml;q=0.9, */*;q=0.8",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            raise ProfileLookupError(f"Steam вернул HTTP {exc.code}.") from exc
        except urllib.error.URLError as exc:
            raise ProfileLookupError(f"Нет соединения со Steam: {exc.reason}") from exc
        except TimeoutError as exc:
            raise ProfileLookupError("Steam не ответил вовремя.") from exc

    def _lookup_official(self, identity: SteamIdentity) -> ProfileInfo:
        current = identity
        if current.steamid64 is None:
            if not current.vanity:
                raise ProfileLookupError("Не указан SteamID или пользовательский адрес.")
            params = urllib.parse.urlencode({"key": self.api_key, "vanityurl": current.vanity})
            url = f"https://api.steampowered.com/ISteamUser/ResolveVanityURL/v1/?{params}"
            payload = json.loads(self._request_bytes(url).decode("utf-8"))
            response = payload.get("response", {})
            if response.get("success") != 1 or not response.get("steamid"):
                raise ProfileLookupError("Пользовательский адрес Steam не найден.")
            current = from_steamid64(int(response["steamid"]), original=identity.original, kind=identity.kind)
            current.vanity = identity.vanity

        params = urllib.parse.urlencode({"key": self.api_key, "steamids": str(current.steamid64)})
        url = f"https://api.steampowered.com/ISteamUser/GetPlayerSummaries/v2/?{params}"
        payload = json.loads(self._request_bytes(url).decode("utf-8"))
        players = payload.get("response", {}).get("players", [])
        if not players:
            raise ProfileLookupError("Steam не вернул данные этого аккаунта.")
        player = players[0]

        visibility = {
            1: "Закрытый профиль",
            2: "Только друзья",
            3: "Публичный профиль",
        }.get(int(player.get("communityvisibilitystate", 0)), "Неизвестно")

        online_state = {
            0: "Не в сети",
            1: "В сети",
            2: "Занят",
            3: "Отошёл",
            4: "Спит",
            5: "Ищет обмен",
            6: "Ищет игру",
        }.get(int(player.get("personastate", 0)), "Неизвестно")

        return ProfileInfo(
            identity=current,
            personaname=player.get("personaname", "Неизвестный аккаунт"),
            profile_url=player.get("profileurl", f"https://steamcommunity.com/profiles/{current.steamid64}/"),
            avatar_url=player.get("avatarfull", ""),
            online_state=online_state,
            visibility=visibility,
            real_name=player.get("realname", ""),
            country_code=player.get("loccountrycode", ""),
        )

    def _lookup_community_xml(self, identity: SteamIdentity) -> ProfileInfo:
        if identity.steamid64 is not None:
            url = f"https://steamcommunity.com/profiles/{identity.steamid64}/?xml=1"
        elif identity.vanity:
            vanity = urllib.parse.quote(identity.vanity, safe="")
            url = f"https://steamcommunity.com/id/{vanity}/?xml=1"
        else:
            raise ProfileLookupError("Не указан SteamID или пользовательский адрес.")

        raw = self._request_bytes(url)
        try:
            root = ET.fromstring(raw)
        except ET.ParseError as exc:
            raise ProfileLookupError("Steam вернул неожиданный ответ.") from exc

        if root.tag.lower() == "response":
            message = (root.findtext("error") or "Профиль Steam не найден.").strip()
            raise ProfileLookupError(message)

        steamid64_text = (root.findtext("steamID64") or "").strip()
        if not steamid64_text.isdigit():
            raise ProfileLookupError("Steam не сообщил SteamID64 аккаунта.")

        resolved_identity = from_steamid64(
            int(steamid64_text),
            original=identity.original,
            kind=identity.kind,
        )
        resolved_identity.vanity = identity.vanity

        privacy_state = (root.findtext("privacyState") or "").strip()
        visibility = {
            "public": "Публичный профиль",
            "friendsonly": "Только друзья",
            "private": "Закрытый профиль",
        }.get(privacy_state.lower(), privacy_state or "Неизвестно")

        state = (root.findtext("onlineState") or "").strip()
        online_state = {
            "online": "В сети",
            "offline": "Не в сети",
            "in-game": "В игре",
        }.get(state.lower(), state or "Неизвестно")

        return ProfileInfo(
            identity=resolved_identity,
            personaname=(root.findtext("steamID") or "Неизвестный аккаунт").strip(),
            profile_url=(root.findtext("customURL") and f"https://steamcommunity.com/id/{root.findtext('customURL')}/")
            or f"https://steamcommunity.com/profiles/{steamid64_text}/",
            avatar_url=(root.findtext("avatarFull") or "").strip(),
            online_state=online_state,
            visibility=visibility,
            real_name=(root.findtext("realname") or "").strip(),
            member_since=(root.findtext("memberSince") or "").strip(),
        )

    def _download_avatar(self, avatar_url: str) -> bytes | None:
        if not avatar_url:
            return None
        try:
            return self._request_bytes(avatar_url)
        except ProfileLookupError:
            return None
