"""数据库字典初始化与校验。"""

from __future__ import annotations

from decimal import Decimal

from academic_backend.config.dictionaries import DEFAULT_RULE_THRESHOLDS, DEFAULT_SYSTEM_CONFIGS
from academic_backend.infrastructure.db_adapter.client import WkgDbClient
from academic_backend.infrastructure.db_adapter.schema import (
    DDL_STATEMENTS,
    REQUIRED_TABLES,
    SCHEMA_VERSION,
)
from academic_backend.infrastructure.unit_of_work import UnitOfWork, UnitOfWorkFactory
from academic_backend.interfaces.errors import (
    DatabaseError,
    ServiceUnavailableError,
)


class SchemaManager:
    """创建/校验数据库字典。

    ``initialize`` 可重复执行：表、索引、默认阈值与配置均使用“存在即跳过”，
    不会覆盖运行期数据；管理员引导由认证模块的初始化器完成。
    """

    def __init__(self, db: WkgDbClient) -> None:
        self._db = db
        self._uow_factory = UnitOfWorkFactory(db)

    def initialize(self) -> None:
        health = self._db.health()
        if health.protocol_version != 2 or not health.capabilities.get("crash_recovery"):
            raise ServiceUnavailableError("数据库未提供 v2 协议或崩溃恢复能力")
        with self._uow_factory.write() as uow:
            for statement in DDL_STATEMENTS:
                uow.execute(statement)
            self._seed_system_configs(uow)
            self._seed_rule_thresholds(uow)
            self._seed_schema_version(uow)

    def verify(self) -> None:
        try:
            with self._uow_factory.read() as uow:
                for table in REQUIRED_TABLES:
                    uow.query(f"SELECT 1 FROM {table} WHERE 1 = 0")
                version = uow.scalar(
                    "SELECT meta_value FROM schema_meta WHERE meta_key = $1",
                    ("schema.version",),
                )
        except DatabaseError as error:
            raise ServiceUnavailableError("数据库字典未初始化或不完整", error.details) from None
        if version is None:
            raise ServiceUnavailableError("数据库字典版本缺失")
        try:
            parsed = int(version)
        except (TypeError, ValueError):
            raise ServiceUnavailableError("数据库字典版本非法") from None
        if parsed != SCHEMA_VERSION:
            raise ServiceUnavailableError(
                "数据库字典版本不受支持",
                {"found": parsed, "expected": SCHEMA_VERSION},
            )

    def is_initialized(self) -> bool:
        try:
            with self._uow_factory.read() as uow:
                return (
                    uow.query_one(
                        "SELECT meta_value FROM schema_meta WHERE meta_key = $1",
                        ("schema.version",),
                    )
                    is not None
                )
        except (DatabaseError, ServiceUnavailableError):
            return False

    @staticmethod
    def _seed_schema_version(uow: UnitOfWork) -> None:
        row = uow.query_one(
            "SELECT meta_value FROM schema_meta WHERE meta_key = $1",
            ("schema.version",),
        )
        if row is None:
            uow.execute(
                "INSERT INTO schema_meta (meta_key, meta_value) VALUES ($1, $2)",
                ("schema.version", str(SCHEMA_VERSION)),
            )
        elif str(row["meta_value"]) != str(SCHEMA_VERSION):
            # schema 2 只新增了独立表（class_course_assignment、classroom_reservation），
            # 没有修改旧表结构；initialize 已先执行 CREATE TABLE IF NOT EXISTS，
            # 因此既有 schema 1 数据库可以原地安全升级。
            if str(row["meta_value"]) == "1" and SCHEMA_VERSION == 2:
                uow.execute(
                    "UPDATE schema_meta SET meta_value = $1, updated_at = CURRENT_TIMESTAMP "
                    "WHERE meta_key = $2",
                    (str(SCHEMA_VERSION), "schema.version"),
                )
                return
            raise ServiceUnavailableError(
                "数据库字典版本不受支持",
                {
                    "found": str(row["meta_value"]),
                    "expected": str(SCHEMA_VERSION),
                },
            )

    @staticmethod
    def _seed_system_configs(uow: UnitOfWork) -> None:
        for key, value in DEFAULT_SYSTEM_CONFIGS.items():
            row = uow.query_one(
                "SELECT config_id FROM system_config WHERE config_key = $1", (key,)
            )
            if row is None:
                uow.execute(
                    "INSERT INTO system_config (config_key, config_value, value_type, description) "
                    "VALUES ($1, $2, $3, $4)",
                    (key, value, "string", "系统默认配置"),
                )

    @staticmethod
    def _seed_rule_thresholds(uow: UnitOfWork) -> None:
        for key, value in DEFAULT_RULE_THRESHOLDS.items():
            row = uow.query_one(
                "SELECT threshold_id FROM rule_threshold WHERE rule_key = $1", (key,)
            )
            if row is None:
                uow.execute(
                    "INSERT INTO rule_threshold (rule_key, numeric_value, description) "
                    "VALUES ($1, $2, $3)",
                    (key, Decimal(str(value)), "默认规则阈值"),
                )
