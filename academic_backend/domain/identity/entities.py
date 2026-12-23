"""身份与权限领域实体。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class Person:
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


@dataclass(frozen=True)
class UserAccount:
    account_id: int
    person_id: int
    username: str
    password_hash: str
    status: str
    created_at: datetime | None
    last_login_at: datetime | None
    updated_at: datetime | None


@dataclass(frozen=True)
class AccountWithPerson:
    account: UserAccount
    person: Person


@dataclass(frozen=True)
class Role:
    role_id: int
    role_code: str
    role_name: str
    description: str | None
    builtin: bool
    status: str
    created_at: datetime | None
    updated_at: datetime | None


@dataclass(frozen=True)
class Permission:
    permission_id: int
    permission_code: str
    permission_name: str
    module: str
    description: str | None
    created_at: datetime | None


@dataclass(frozen=True)
class RegistrationRequest:
    request_id: int
    applicant_name: str
    id_number: str | None
    desired_username: str
    contact: str | None
    email: str | None
    password_hash: str
    reason: str | None
    status: str
    submitted_at: datetime | None
    reviewed_by: int | None
    reviewed_at: datetime | None
    review_remark: str | None


@dataclass(frozen=True)
class RoleRequest:
    request_id: int
    account_id: int
    role_id: int
    reason: str | None
    status: str
    submitted_at: datetime | None
    reviewed_by: int | None
    reviewed_at: datetime | None
    review_remark: str | None
    role_code: str | None = None


@dataclass(frozen=True)
class AuditLog:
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
    correlation_id: str | None
    created_at: datetime | None
