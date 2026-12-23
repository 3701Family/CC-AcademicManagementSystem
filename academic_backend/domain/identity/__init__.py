"""身份与权限域。"""

from academic_backend.domain.identity.entities import (
    AccountWithPerson,
    AuditLog,
    Permission,
    Person,
    RegistrationRequest,
    Role,
    RoleRequest,
    UserAccount,
)

__all__ = [
    "AccountWithPerson",
    "AuditLog",
    "Permission",
    "Person",
    "RegistrationRequest",
    "Role",
    "RoleRequest",
    "UserAccount",
]
