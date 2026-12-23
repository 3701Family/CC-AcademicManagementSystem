"""数据库初始化编排：建表、内置权限/角色、初始管理员。"""

from __future__ import annotations

from academic_backend.domain.identity import rules as identity_rules
from academic_backend.infrastructure.audit import AuditService
from academic_backend.infrastructure.db_adapter.client import WkgDbClient
from academic_backend.infrastructure.db_adapter.schema_manager import SchemaManager
from academic_backend.infrastructure.repositories.identity import IdentityRepository
from academic_backend.infrastructure.security.password import PasswordHasher
from academic_backend.infrastructure.security.rbac import seed_identity_defaults
from academic_backend.infrastructure.unit_of_work import UnitOfWorkFactory
from academic_backend.interfaces.errors import BusinessRuleError, ValidationError


class DatabaseInitializer:
    def __init__(self, db: WkgDbClient, password_hasher: PasswordHasher | None = None) -> None:
        self._db = db
        self._uow = UnitOfWorkFactory(db)
        self._passwords = password_hasher or PasswordHasher()
        self._audit = AuditService()

    def initialize(
        self,
        *,
        admin_username: str | None = None,
        admin_password: str | None = None,
        admin_full_name: str = "系统管理员",
    ) -> int | None:
        SchemaManager(self._db).initialize()
        with self._uow.write() as uow:
            seed_identity_defaults(uow)
        if admin_username is not None or admin_password is not None:
            if not admin_username or not admin_password:
                raise ValidationError("初始化管理员必须同时提供用户名和口令")
            return self.ensure_admin(admin_username, admin_password, admin_full_name)
        return None

    def ensure_admin(self, username: str, password: str, full_name: str = "系统管理员") -> int:
        normalized = identity_rules.normalize_username(username)
        username_check = identity_rules.validate_username(normalized)
        if not username_check.allowed:
            raise ValidationError(username_check.reason)
        password_check = identity_rules.validate_password(password)
        if not password_check.allowed:
            raise ValidationError(password_check.reason)
        password_hash = self._passwords.hash(password)

        with self._uow.write() as uow:
            repo = IdentityRepository(uow)
            existing = repo.get_account_by_username(normalized)
            if existing is not None:
                if repo.has_active_role(existing.account_id, "admin"):
                    return existing.account_id
                raise BusinessRuleError("引导管理员用户名已被非管理员账号占用")
            admin_role = repo.get_role_by_code("admin")
            if admin_role is None:
                raise BusinessRuleError("内置管理员角色尚未初始化")
            person_id = repo.insert_person(full_name=full_name)
            account_id = repo.insert_account(person_id, normalized, password_hash)
            repo.assign_role(account_id, admin_role.role_id, None)
            self._audit.record(
                uow,
                action="system.bootstrap_admin",
                actor_username="bootstrap",
                target_type="account",
                target_id=account_id,
                detail={"username": normalized},
            )
        return account_id
