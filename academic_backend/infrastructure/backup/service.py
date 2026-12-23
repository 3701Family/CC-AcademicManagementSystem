"""WKGDB 数据目录冷备与恢复编排。

冷备要求在 WKGDB 已停止时执行；本服务只复制已关闭的数据目录，不宣称支持热备。
"""

from __future__ import annotations

import hashlib
import json
import secrets
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from academic_backend.interfaces.dto.system import (
    BackupInfoDTO,
    BackupVerificationDTO,
    RestoreResultDTO,
)
from academic_backend.interfaces.errors import (
    BusinessRuleError,
    InternalError,
    NotFoundError,
    ServiceUnavailableError,
    ValidationError,
)

_MANIFEST = "manifest.json"
_DATA_DIR = "data"


def _sha256_file(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def _canonical_checksum(payload: dict[str, Any]) -> str:
    canonical = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


class BackupService:
    def __init__(
        self,
        *,
        source_data_dir: Path | None,
        backup_dir: Path | None,
        database_reachable: Callable[[], bool],
    ) -> None:
        self._source = source_data_dir
        self._backup_dir = backup_dir
        self._database_reachable = database_reachable

    # ---------------------------------------------------------------- helpers
    def _require_config(self) -> tuple[Path, Path]:
        if self._source is None:
            raise ServiceUnavailableError("未配置 ACADEMIC_DATABASE_DATA_DIR")
        if self._backup_dir is None:
            raise ServiceUnavailableError("未配置 ACADEMIC_BACKUP_DIR")
        source = self._source.resolve()
        backup = self._backup_dir.resolve()
        if backup == source or source in backup.parents:
            raise ValidationError("备份目录不能位于数据库数据目录内")
        return source, backup

    @staticmethod
    def _now() -> datetime:
        return datetime.now()

    @staticmethod
    def _timestamp() -> str:
        return datetime.now().strftime("%Y%m%d-%H%M%S")

    def _resolve_backup(self, backup_path: str) -> Path:
        _, backup_root = self._require_config()
        candidate = Path(backup_path).resolve()
        if backup_root not in candidate.parents and candidate != backup_root:
            raise ValidationError("备份路径必须位于配置的备份目录内")
        if not candidate.is_dir():
            raise NotFoundError("备份不存在", {"backup_path": str(candidate)})
        if not (candidate / _MANIFEST).is_file():
            raise NotFoundError("备份缺少 manifest.json", {"backup_path": str(candidate)})
        return candidate

    def _read_manifest(self, backup_path: Path) -> dict[str, Any]:
        try:
            raw = json.loads((backup_path / _MANIFEST).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise ServiceUnavailableError("备份 manifest 无法读取") from None
        if not isinstance(raw, dict) or not isinstance(raw.get("payload"), dict):
            raise ServiceUnavailableError("备份 manifest 格式非法")
        return raw

    def list_backups(self) -> list[BackupInfoDTO]:
        if self._backup_dir is None:
            return []
        backup_root = self._backup_dir.resolve()
        if not backup_root.is_dir():
            return []
        items: list[BackupInfoDTO] = []
        for child in backup_root.iterdir():
            if not child.is_dir() or not (child / _MANIFEST).is_file():
                continue
            try:
                manifest = self._read_manifest(child)
            except ServiceUnavailableError:
                continue
            items.append(self._to_info(child, manifest))
        items.sort(key=lambda item: item.created_at or datetime.min, reverse=True)
        return items

    def verify_backup(self, backup_path: str) -> BackupVerificationDTO:
        path = self._resolve_backup(backup_path)
        raw = self._read_manifest(path)
        payload = raw["payload"]
        errors: list[str] = []
        checksum = _canonical_checksum(payload)
        if checksum != raw.get("checksum"):
            errors.append("manifest checksum mismatch")
        files = payload.get("files")
        if not isinstance(files, list):
            files = []
            errors.append("manifest files missing")
        data_root = path / _DATA_DIR
        for entry in files:
            if not isinstance(entry, dict):
                errors.append("manifest file entry invalid")
                continue
            relative = str(entry.get("path", ""))
            candidate = (data_root / relative).resolve()
            if data_root not in candidate.parents:
                errors.append(f"file path escapes backup: {relative}")
                continue
            if not candidate.is_file():
                errors.append(f"file missing: {relative}")
                continue
            actual_checksum, actual_size = _sha256_file(candidate)
            if actual_checksum != entry.get("sha256"):
                errors.append(f"file checksum mismatch: {relative}")
            if actual_size != entry.get("size"):
                errors.append(f"file size mismatch: {relative}")
        return BackupVerificationDTO(
            backup_name=path.name,
            backup_path=str(path),
            verified=not errors,
            file_count=int(payload.get("file_count", 0)),
            total_bytes=int(payload.get("total_bytes", 0)),
            errors=tuple(errors[:20]),
        )

    # ---------------------------------------------------------------- create
    def create_cold_backup(self, note: str | None, actor: str) -> BackupInfoDTO:
        source, backup_root = self._require_config()
        if self._database_reachable():
            raise BusinessRuleError("冷备前必须先停止 WKGDB 服务")
        if not source.is_dir():
            raise ServiceUnavailableError("数据库数据目录不存在")
        backup_root.mkdir(parents=True, exist_ok=True)
        name = f"backup-{self._timestamp()}-{secrets.token_hex(3)}"
        target = backup_root / name
        staging = backup_root / f"{name}.partial"
        try:
            staging.mkdir(parents=True)
            shutil.copytree(source, staging / _DATA_DIR)
            files: list[dict[str, Any]] = []
            total_bytes = 0
            data_root = staging / _DATA_DIR
            for file_path in sorted(data_root.rglob("*")):
                if not file_path.is_file():
                    continue
                relative = file_path.relative_to(data_root).as_posix()
                checksum, size = _sha256_file(file_path)
                files.append({"path": relative, "size": size, "sha256": checksum})
                total_bytes += size
            payload = {
                "format": 1,
                "backup_name": name,
                "created_at": self._now().isoformat(),
                "actor": actor,
                "note": note,
                "source_data_dir": str(source),
                "file_count": len(files),
                "total_bytes": total_bytes,
                "files": files,
            }
            manifest = {"checksum": _canonical_checksum(payload), "payload": payload}
            (staging / _MANIFEST).write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            staging.rename(target)
        except OSError as error:
            if staging.exists():
                shutil.rmtree(staging, ignore_errors=True)
            raise InternalError("冷备失败", {"reason": type(error).__name__}) from None
        return self._to_info(target, self._read_manifest(target))

    # --------------------------------------------------------------- restore
    def restore_cold_backup(
        self, backup_path: str, actor: str, confirm: bool
    ) -> RestoreResultDTO:
        if not confirm:
            raise ValidationError("恢复操作必须显式 confirm=True")
        source, backup_root = self._require_config()
        if self._database_reachable():
            raise BusinessRuleError("恢复前必须先停止 WKGDB 服务")
        backup = self._resolve_backup(backup_path)
        verification = self.verify_backup(str(backup))
        if not verification.verified:
            raise BusinessRuleError("备份校验失败，拒绝恢复")
        manifest = self._read_manifest(backup)
        payload = manifest["payload"]
        token = secrets.token_hex(3)
        staging = source.parent / f"{source.name}.restore-staging-{token}"
        previous: Path | None = None
        try:
            staging.mkdir(parents=True)
            shutil.copytree(backup / _DATA_DIR, staging / _DATA_DIR)
            if source.exists():
                previous = source.parent / f"{source.name}.pre-restore-{self._timestamp()}-{token}"
                source.rename(previous)
            (staging / _DATA_DIR).rename(source)
            shutil.rmtree(staging, ignore_errors=True)
        except OSError as error:
            if previous is not None and previous.exists() and not source.exists():
                try:
                    previous.rename(source)
                except OSError:
                    pass
            if staging.exists():
                shutil.rmtree(staging, ignore_errors=True)
            raise InternalError("恢复失败", {"reason": type(error).__name__}) from None
        self._append_operations_log(
            backup_root,
            {
                "event": "restore",
                "at": self._now().isoformat(),
                "actor": actor,
                "backup": str(backup),
                "restored_to": str(source),
                "previous_data_dir": str(previous) if previous else None,
            },
        )
        return RestoreResultDTO(
            backup_path=str(backup),
            restored_to=str(source),
            previous_data_dir=str(previous) if previous else None,
            file_count=int(payload.get("file_count", 0)),
            total_bytes=int(payload.get("total_bytes", 0)),
        )

    # ---------------------------------------------------------------- mapping
    def _to_info(self, path: Path, manifest: dict[str, Any]) -> BackupInfoDTO:
        payload = manifest["payload"]
        created_at: datetime | None
        try:
            created_at = datetime.fromisoformat(str(payload.get("created_at")))
        except ValueError:
            created_at = None
        return BackupInfoDTO(
            backup_name=str(payload.get("backup_name", path.name)),
            backup_path=str(path),
            checksum=str(manifest.get("checksum", "")),
            file_count=int(payload.get("file_count", 0)),
            total_bytes=int(payload.get("total_bytes", 0)),
            created_at=created_at,
            actor=payload.get("actor"),
            note=payload.get("note"),
            source_data_dir=payload.get("source_data_dir"),
        )

    @staticmethod
    def _append_operations_log(backup_root: Path, event: dict[str, Any]) -> None:
        try:
            with (backup_root / "operations.log").open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
        except OSError:
            pass
