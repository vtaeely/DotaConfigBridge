from __future__ import annotations

import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from app.models import SteamAccount


class TransferError(RuntimeError):
    pass


@dataclass(slots=True)
class TransferOptions:
    copy_remote: bool = True
    copy_local_cfg: bool = False
    create_backup: bool = True


@dataclass(slots=True)
class TransferReport:
    copied: list[str]
    backup_path: Path | None


def running_blockers() -> list[str]:
    blockers: list[str] = []
    try:
        import psutil
        interesting = {"steam.exe": "Steam", "dota2.exe": "Dota 2"}
        found: set[str] = set()
        for process in psutil.process_iter(["name"]):
            name = (process.info.get("name") or "").lower()
            if name in interesting:
                found.add(interesting[name])
        blockers.extend(sorted(found))
    except Exception:
        # Если psutil не смог прочитать процессы, не блокируем перенос без доказательства.
        pass
    return blockers


def _backup_directory(source: Path, backup_destination: Path) -> None:
    if not source.exists():
        return
    backup_destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, backup_destination)


def _replace_directory(source: Path, destination: Path) -> None:
    if not source.is_dir():
        raise TransferError(f"Исходная папка не найдена: {source}")
    if destination.exists():
        shutil.rmtree(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, destination)


def transfer_dota_config(
    source: SteamAccount,
    target: SteamAccount,
    options: TransferOptions,
) -> TransferReport:
    if source.account_id == target.account_id:
        raise TransferError("Источник и получатель не могут быть одним аккаунтом.")

    if not options.copy_remote and not options.copy_local_cfg:
        raise TransferError("Выберите хотя бы один тип настроек.")

    blockers = running_blockers()
    if blockers:
        raise TransferError(
            "Перед переносом полностью закройте: " + ", ".join(blockers) + ". "
            "Иначе Steam Cloud или игра могут перезаписать файлы."
        )

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    backup_root = target.dota_root / "DotaConfigBridge_backups" / timestamp
    copied: list[str] = []

    if options.copy_remote:
        if not source.remote_path.is_dir():
            raise TransferError(f"У источника нет папки Dota 2 remote: {source.remote_path}")
        if options.create_backup:
            _backup_directory(target.remote_path, backup_root / "remote")
        _replace_directory(source.remote_path, target.remote_path)
        copied.append("игровые настройки и бинды (remote)")

    if options.copy_local_cfg:
        if not source.local_cfg_path.is_dir():
            raise TransferError(f"У источника нет локального cfg: {source.local_cfg_path}")
        if options.create_backup:
            _backup_directory(target.local_cfg_path, backup_root / "local" / "cfg")
        _replace_directory(source.local_cfg_path, target.local_cfg_path)
        copied.append("локальные и графические настройки (local/cfg)")

    backup_path = backup_root if options.create_backup and backup_root.exists() else None
    return TransferReport(copied=copied, backup_path=backup_path)
