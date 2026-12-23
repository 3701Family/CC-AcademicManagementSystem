"""身份与权限 DTO。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

from academic_backend.domain.identity.entities import (
    AuditLog,
    Permission,
    Person,
    RegistrationRequest,
    Role,
    RoleRequest,
    UserAccount,
)
from academic_backend.interfaces.dto.common import PageRequest
from academic_backend.interfaces.dto.serialize import Dto

_SENSITIVE = {"sensitive": True}


# ------------------------------------------------------------------ 认证
@dataclass(frozen=True)
class LoginRequest(Dto):
    username: str
    password: str = field(metadata=_SENSITIVE)
    client_name: str = ""


@dataclass(frozen=True)
class LoginResult(Dto):
    session_token: str
    account_id: int
    username: str
    person_id: int
    roles: tuple[str, ...]
    permissions: tuple[str, ...]
    expires_at: datetime


@dataclass(frozen=True)
class SessionInfo(Dto):
    account_id: int
    username: str
    person_id: int
    roles: tuple[str, ...]
    permissions: tuple[str, ...]
    expires_at: datetime | None


@dataclass(frozen=True)
class PermissionView(Dto):
    roles: tuple[str, ...]
    permissions: tuple[str, ...]


@dataclass(frozen=True)
class ChangePasswordRequest(Dto):
    old_password: str = field(metadata=_SENSITIVE)
    new_password: str = field(metadata=_SENSITIVE)


# -------------------------------------------------------------- 账号/人员
@dataclass(frozen=True)
class PersonDTO(Dto):
    person_id: int
    full_name: str
    gender: str | None
    birth_date: date | None
    phone: str | None
    email: str | None
    id_number: str | None
    status: str
    created_at: datetime | None
    updated_at: datetime | None

    @classmethod
    def from_entity(cls, entity: Person) -> "PersonDTO":
        return cls(
            person_id=entity.person_id,
            full_name=entity.full_name,
            gender=entity.gender,
            birth_date=entity.birth_date,
            phone=entity.phone,
            email=entity.email,
            id_number=entity.id_number,
            status=entity.status,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )


@dataclass(frozen=True)
class AccountDTO(Dto):
    account_id: int
    person_id: int
    username: str
    status: str
    created_at: datetime | None
    last_login_at: datetime | None

    @classmethod
    def from_entity(cls, entity: UserAccount) -> "AccountDTO":
        return cls(
            account_id=entity.account_id,
            person_id=entity.person_id,
            username=entity.username,
            status=entity.status,
            created_at=entity.created_at,
            last_login_at=entity.last_login_at,
        )


@dataclass(frozen=True)
class RoleDTO(Dto):
    role_id: int
    role_code: str
    role_name: str
    description: str | None
    builtin: bool
    status: str

    @classmethod
    def from_entity(cls, entity: Role) -> "RoleDTO":
        return cls(
            role_id=entity.role_id,
            role_code=entity.role_code,
            role_name=entity.role_name,
            description=entity.description,
            builtin=entity.builtin,
            status=entity.status,
        )


@dataclass(frozen=True)
class PermissionDTO(Dto):
    permission_code: str
    permission_name: str
    module: str
    description: str | None

    @classmethod
    def from_entity(cls, entity: Permission) -> "PermissionDTO":
        return cls(
            permission_code=entity.permission_code,
            permission_name=entity.permission_name,
            module=entity.module,
            description=entity.description,
        )


@dataclass(frozen=True)
class AccountAccessDTO(Dto):
    account_id: int
    roles: tuple[str, ...]
    permissions: tuple[str, ...]


@dataclass(frozen=True)
class CreatePersonRequest(Dto):
    full_name: str
    gender: str | None = None
    birth_date: date | None = None
    phone: str | None = None
    email: str | None = None
    id_number: str | None = None


@dataclass(frozen=True)
class UpdatePersonRequest(Dto):
    person_id: int
    full_name: str
    gender: str | None = None
    birth_date: date | None = None
    phone: str | None = None
    email: str | None = None
    id_number: str | None = None


@dataclass(frozen=True)
class CreateAccountRequest(Dto):
    person_id: int
    username: str
    password: str = field(metadata=_SENSITIVE)
    role_codes: tuple[str, ...] = ()


@dataclass(frozen=True)
class CreateRoleRequest(Dto):
    role_code: str
    role_name: str
    description: str = ""


@dataclass(frozen=True)
class GrantRoleRequest(Dto):
    account_id: int
    role_code: str


@dataclass(frozen=True)
class GrantPermissionRequest(Dto):
    role_code: str
    permission_code: str


@dataclass(frozen=True)
class ResetPasswordRequest(Dto):
    account_id: int
    new_password: str = field(metadata=_SENSITIVE)


@dataclass(frozen=True)
class AccountStatusRequest(Dto):
    account_id: int
    enabled: bool


# -------------------------------------------------------------- 申请/审核
@dataclass(frozen=True)
class RegistrationSubmitRequest(Dto):
    applicant_name: str
    desired_username: str
    password: str = field(metadata=_SENSITIVE)
    contact: str | None = None
    email: str | None = None
    id_number: str | None = None
    reason: str = ""


@dataclass(frozen=True)
class RegistrationReviewRequest(Dto):
    request_id: int
    approved: bool
    role_codes: tuple[str, ...] = ("student",)
    remark: str = ""
    idempotency_key: str | None = None


@dataclass(frozen=True)
class RoleRequestSubmitRequest(Dto):
    role_code: str
    reason: str = ""


@dataclass(frozen=True)
class RoleRequestReviewRequest(Dto):
    request_id: int
    approved: bool
    remark: str = ""
    idempotency_key: str | None = None


@dataclass(frozen=True)
class RegistrationRequestDTO(Dto):
    request_id: int
    applicant_name: str
    desired_username: str
    contact: str | None
    email: str | None
    reason: str | None
    status: str
    submitted_at: datetime | None
    reviewed_by: int | None
    reviewed_at: datetime | None
    review_remark: str | None

    @classmethod
    def from_entity(cls, entity: RegistrationRequest) -> "RegistrationRequestDTO":
        return cls(
            request_id=entity.request_id,
            applicant_name=entity.applicant_name,
            desired_username=entity.desired_username,
            contact=entity.contact,
            email=entity.email,
            reason=entity.reason,
            status=entity.status,
            submitted_at=entity.submitted_at,
            reviewed_by=entity.reviewed_by,
            reviewed_at=entity.reviewed_at,
            review_remark=entity.review_remark,
        )


@dataclass(frozen=True)
class RoleRequestDTO(Dto):
    request_id: int
    account_id: int
    role_id: int
    role_code: str | None
    reason: str | None
    status: str
    submitted_at: datetime | None
    reviewed_by: int | None
    reviewed_at: datetime | None
    review_remark: str | None

    @classmethod
    def from_entity(cls, entity: RoleRequest) -> "RoleRequestDTO":
        return cls(
            request_id=entity.request_id,
            account_id=entity.account_id,
            role_id=entity.role_id,
            role_code=entity.role_code,
            reason=entity.reason,
            status=entity.status,
            submitted_at=entity.submitted_at,
            reviewed_by=entity.reviewed_by,
            reviewed_at=entity.reviewed_at,
            review_remark=entity.review_remark,
        )


@dataclass(frozen=True)
class AuditLogDTO(Dto):
    audit_id: int
    actor_account_id: int | None
    actor_username: str
    action: str
    target_type: str | None
    target_id: str | None
    detail: str | None
    result: str
    ip_address: str | None
    client_name: str | None
    created_at: datetime | None

    @classmethod
    def from_entity(cls, entity: AuditLog) -> "AuditLogDTO":
        return cls(
            audit_id=entity.audit_id,
            actor_account_id=entity.actor_account_id,
            actor_username=entity.actor_username,
            action=entity.action,
            target_type=entity.target_type,
            target_id=entity.target_id,
            detail=entity.detail,
            result=entity.result,
            ip_address=entity.ip_address,
            client_name=entity.client_name,
            created_at=entity.created_at,
        )


# ---------------------------------------------------------------- 查询条件
@dataclass(frozen=True)
class PersonQueryRequest(Dto):
    page: PageRequest = field(default_factory=PageRequest)
    keyword: str | None = None
    status: str | None = None


@dataclass(frozen=True)
class AccountQueryRequest(Dto):
    page: PageRequest = field(default_factory=PageRequest)
    keyword: str | None = None
    status: str | None = None


@dataclass(frozen=True)
class RegistrationQueryRequest(Dto):
    page: PageRequest = field(default_factory=PageRequest)
    status: str | None = None


@dataclass(frozen=True)
class RoleRequestQueryRequest(Dto):
    page: PageRequest = field(default_factory=PageRequest)
    status: str | None = None


@dataclass(frozen=True)
class AuditQueryRequest(Dto):
    page: PageRequest = field(default_factory=PageRequest)
    actor_username: str | None = None
    action: str | None = None
    target_type: str | None = None
    result: str | None = None
    date_from: date | None = None
    date_to: date | None = None
