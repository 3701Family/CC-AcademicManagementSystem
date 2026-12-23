"""写操作幂等记录。"""

from __future__ import annotations

import hashlib
import json

from academic_backend.infrastructure.unit_of_work import UnitOfWork
from academic_backend.interfaces.dto.common import OperationResult
from academic_backend.interfaces.dto.serialize import to_primitive
from academic_backend.interfaces.errors import IdempotencyConflictError, ValidationError

_MAX_KEY_LENGTH = 128


def request_fingerprint(payload: object) -> str:
    """对业务请求参数生成稳定摘要（不含幂等键本身）。"""

    canonical = json.dumps(
        to_primitive(payload), ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class IdempotencyStore:
    """在同一次事务内读取/写入幂等结果。

    幂等记录与业务写入一起提交；失败回滚时不会留下“成功”的幂等记录。
    """

    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    def lookup(self, operation: str, key: str | None, fingerprint: str) -> OperationResult | None:
        if key is None:
            return None
        if not key or len(key) > _MAX_KEY_LENGTH:
            raise ValidationError("幂等键不合法")
        row = self._uow.query_one(
            "SELECT operation, request_hash, result_json FROM idempotency_record "
            "WHERE idempotency_key = $1",
            (key,),
        )
        if row is None:
            return None
        if row["operation"] != operation or row["request_hash"] != fingerprint:
            raise IdempotencyConflictError("幂等键已被其它请求使用")
        try:
            payload = json.loads(row["result_json"])
        except (TypeError, ValueError):
            raise IdempotencyConflictError("幂等记录损坏") from None
        if not isinstance(payload, dict):
            raise IdempotencyConflictError("幂等记录损坏")
        return OperationResult.from_dict(payload)

    def save(
        self,
        operation: str,
        key: str | None,
        fingerprint: str,
        result: OperationResult,
    ) -> None:
        if key is None:
            return
        self._uow.execute(
            "INSERT INTO idempotency_record "
            "(idempotency_key, operation, request_hash, result_json) "
            "VALUES ($1, $2, $3, $4)",
            (key, operation, fingerprint, json.dumps(result.to_dict(), ensure_ascii=False)),
        )
