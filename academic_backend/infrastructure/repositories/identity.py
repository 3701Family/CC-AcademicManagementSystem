"""身份与权限 Repository。"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from academic_backend.domain.identity.entities import (
    AccountWithPerson,
    Permission,
    Person,
    RegistrationRequest,
    Role,
    RoleRequest,
    UserAccount,
)
from academic_backend.infrastructure.repositories.base import BaseRepository
from academic_backend.infrastructure.repositories.mapping import to_bool, to_date, to_datetime
from academic_backend.interfaces.dto.common import PageRequest


class IdentityRepository(BaseRepository):
    # ---------------------------------------------------------------- person
    def insert_person(
        self,
        *,
        full_name: str,
        gender: str | None = None,
        birth_date: date | None = None,
        phone: str | None = None,
        email: str | None = None,
        id_number: str | None = None,
    ) -> int:
        person_id = self._uow.scalar(
            "INSERT INTO person (full_name, gender, birth_date, phone, email, id_number) "
            "VALUES ($1, $2, $3, $4, $5, $6) RETURNING person_id",
            (full_name, gender, birth_date, phone, email, id_number),
        )
        return int(person_id)

    def update_person(
        self,
        person_id: int,
        *,
        full_name: str,
        gender: str | None,
        birth_date: date | None,
        phone: str | None,
        email: str | None,
        id_number: str | None,
    ) -> None:
        self._execute(
            "UPDATE person SET full_name = $1, gender = $2, birth_date = $3, phone = $4, "
            "email = $5, id_number = $6, updated_at = CURRENT_TIMESTAMP WHERE person_id = $7",
            (full_name, gender, birth_date, phone, email, id_number, person_id),
        )

    def get_person(self, person_id: int) -> Person | None:
        row = self._query_one("SELECT * FROM person WHERE person_id = $1", (person_id,))
        return self._person(row) if row else None

    def list_persons(
        self,
        page: PageRequest,
        keyword: str | None = None,
        status: str | None = None,
    ) -> tuple[list[Person], int]:
        conditions: list[str] = []
        params: list[Any] = []
        if keyword:
            params.append(f"%{keyword.strip().lower()}%")
            index = len(params)
            conditions.append(
                f"(LOWER(full_name) LIKE ${index} OR LOWER(COALESCE(phone, '')) LIKE ${index} "
                f"OR LOWER(COALESCE(email, '')) LIKE ${index})"
            )
        if status:
            params.append(status)
            conditions.append(f"status = ${len(params)}")
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        total = int(self._scalar(f"SELECT COUNT(*) FROM person{where}", tuple(params), 0))
        rows = self._query(
            f"SELECT * FROM person{where} ORDER BY person_id DESC "
            f"LIMIT {page.limit} OFFSET {page.offset}",
            tuple(params),
        )
        return [self._person(row) for row in rows], total

    # --------------------------------------------------------------- account
    def insert_account(self, person_id: int, username: str, password_hash: str) -> int:
        account_id = self._uow.scalar(
            "INSERT INTO user_account (person_id, username, password_hash) "
            "VALUES ($1, $2, $3) RETURNING account_id",
            (person_id, username, password_hash),
        )
        return int(account_id)

    def get_account(self, account_id: int) -> UserAccount | None:
        row = self._query_one("SELECT * FROM user_account WHERE account_id = $1", (account_id,))
        return self._account(row) if row else None

    def get_account_by_username(self, username: str) -> UserAccount | None:
        row = self._query_one("SELECT * FROM user_account WHERE username = $1", (username,))
        return self._account(row) if row else None

    def get_account_by_person(self, person_id: int) -> UserAccount | None:
        row = self._query_one("SELECT * FROM user_account WHERE person_id = $1", (person_id,))
        return self._account(row) if row else None

    def get_account_with_person(self, account_id: int) -> AccountWithPerson | None:
        row = self._query_one(
            "SELECT a.account_id, a.person_id, a.username, a.password_hash, a.status, "
            "a.created_at AS account_created_at, a.last_login_at, a.updated_at AS account_updated_at, "
            "p.full_name, p.gender, p.birth_date, p.phone, p.email, p.id_number, "
            "p.status AS person_status, p.created_at AS person_created_at, "
            "p.updated_at AS person_updated_at "
            "FROM user_account a JOIN person p ON p.person_id = a.person_id "
            "WHERE a.account_id = $1",
            (account_id,),
        )
        return self._account_with_person(row) if row else None

    def get_account_with_person_by_username(self, username: str) -> AccountWithPerson | None:
        row = self._query_one(
            "SELECT a.account_id, a.person_id, a.username, a.password_hash, a.status, "
            "a.created_at AS account_created_at, a.last_login_at, a.updated_at AS account_updated_at, "
            "p.full_name, p.gender, p.birth_date, p.phone, p.email, p.id_number, "
            "p.status AS person_status, p.created_at AS person_created_at, "
            "p.updated_at AS person_updated_at "
            "FROM user_account a JOIN person p ON p.person_id = a.person_id "
            "WHERE a.username = $1",
            (username,),
        )
        return self._account_with_person(row) if row else None

    def list_accounts(
        self,
        page: PageRequest,
        keyword: str | None = None,
        status: str | None = None,
    ) -> tuple[list[UserAccount], int]:
        conditions: list[str] = []
        params: list[Any] = []
        if keyword:
            params.append(f"%{keyword.strip().lower()}%")
            conditions.append(f"LOWER(username) LIKE ${len(params)}")
        if status:
            params.append(status)
            conditions.append(f"status = ${len(params)}")
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        total = int(self._scalar(f"SELECT COUNT(*) FROM user_account{where}", tuple(params), 0))
        rows = self._query(
            f"SELECT * FROM user_account{where} ORDER BY account_id DESC "
            f"LIMIT {page.limit} OFFSET {page.offset}",
            tuple(params),
        )
        return [self._account(row) for row in rows], total

    def account_exists_username(self, username: str) -> bool:
        return self._query_one(
            "SELECT account_id FROM user_account WHERE username = $1", (username,)
        ) is not None

    def update_last_login(self, account_id: int) -> None:
        self._execute(
            "UPDATE user_account SET last_login_at = CURRENT_TIMESTAMP, "
            "updated_at = CURRENT_TIMESTAMP WHERE account_id = $1",
            (account_id,),
        )

    def update_password(self, account_id: int, password_hash: str) -> None:
        self._execute(
            "UPDATE user_account SET password_hash = $1, updated_at = CURRENT_TIMESTAMP "
            "WHERE account_id = $2",
            (password_hash, account_id),
        )

    def set_account_status(self, account_id: int, status: str) -> None:
        self._execute(
            "UPDATE user_account SET status = $1, updated_at = CURRENT_TIMESTAMP "
            "WHERE account_id = $2",
            (status, account_id),
        )

    # ----------------------------------------------------------------- roles
    def insert_role(
        self,
        role_code: str,
        role_name: str,
        description: str,
        builtin: bool = False,
    ) -> int:
        role_id = self._uow.scalar(
            "INSERT INTO sys_role (role_code, role_name, description, builtin) "
            "VALUES ($1, $2, $3, $4) RETURNING role_id",
            (role_code, role_name, description, builtin),
        )
        return int(role_id)

    def get_role_by_id(self, role_id: int) -> Role | None:
        row = self._query_one("SELECT * FROM sys_role WHERE role_id = $1", (role_id,))
        return self._role(row) if row else None

    def get_role_by_code(self, role_code: str) -> Role | None:
        row = self._query_one("SELECT * FROM sys_role WHERE role_code = $1", (role_code,))
        return self._role(row) if row else None

    def list_roles(self) -> list[Role]:
        return [self._role(row) for row in self._query("SELECT * FROM sys_role ORDER BY role_id")]

    def list_account_roles(self, account_id: int) -> list[Role]:
        rows = self._query(
            "SELECT r.* FROM sys_account_role ar JOIN sys_role r ON r.role_id = ar.role_id "
            "WHERE ar.account_id = $1 AND ar.status = 'active' AND r.status = 'active' "
            "ORDER BY r.role_id",
            (account_id,),
        )
        return [self._role(row) for row in rows]

    def list_account_permissions(self, account_id: int) -> list[str]:
        rows = self._query(
            "SELECT DISTINCT p.permission_code FROM sys_account_role ar "
            "JOIN sys_role r ON r.role_id = ar.role_id AND r.status = 'active' "
            "JOIN sys_role_permission rp ON rp.role_id = r.role_id "
            "JOIN sys_permission p ON p.permission_id = rp.permission_id "
            "WHERE ar.account_id = $1 AND ar.status = 'active' "
            "ORDER BY p.permission_code",
            (account_id,),
        )
        return [str(row["permission_code"]) for row in rows]

    def get_account_role(self, account_id: int, role_id: int) -> dict[str, Any] | None:
        return self._query_one(
            "SELECT account_role_id, status FROM sys_account_role "
            "WHERE account_id = $1 AND role_id = $2",
            (account_id, role_id),
        )

    def assign_role(self, account_id: int, role_id: int, assigned_by: int | None) -> int:
        existing = self.get_account_role(account_id, role_id)
        if existing is None:
            account_role_id = self._uow.scalar(
                "INSERT INTO sys_account_role (account_id, role_id, status, assigned_by) "
                "VALUES ($1, $2, 'active', $3) RETURNING account_role_id",
                (account_id, role_id, assigned_by),
            )
            return int(account_role_id)
        self._execute(
            "UPDATE sys_account_role SET status = 'active', assigned_at = CURRENT_TIMESTAMP, "
            "assigned_by = $1, revoked_at = NULL, revoked_by = NULL WHERE account_role_id = $2",
            (assigned_by, existing["account_role_id"]),
        )
        return int(existing["account_role_id"])

    def revoke_role(self, account_id: int, role_id: int, revoked_by: int | None) -> int:
        result = self._execute(
            "UPDATE sys_account_role SET status = 'inactive', revoked_at = CURRENT_TIMESTAMP, "
            "revoked_by = $1 WHERE account_id = $2 AND role_id = $3 AND status = 'active'",
            (revoked_by, account_id, role_id),
        )
        return int(result.affected_rows or 0)

    def has_active_role(self, account_id: int, role_code: str) -> bool:
        return (
            self._query_one(
                "SELECT ar.account_role_id FROM sys_account_role ar "
                "JOIN sys_role r ON r.role_id = ar.role_id "
                "WHERE ar.account_id = $1 AND ar.status = 'active' "
                "AND r.status = 'active' AND r.role_code = $2",
                (account_id, role_code),
            )
            is not None
        )

    def count_active_admins(self) -> int:
        return int(
            self._scalar(
                "SELECT COUNT(DISTINCT ar.account_id) FROM sys_account_role ar "
                "JOIN sys_role r ON r.role_id = ar.role_id "
                "JOIN user_account a ON a.account_id = ar.account_id "
                "WHERE ar.status = 'active' AND r.status = 'active' "
                "AND r.role_code = 'admin' AND a.status = 'active'",
                (),
                0,
            )
        )

    # ----------------------------------------------------------- permissions
    def insert_permission(
        self,
        permission_code: str,
        permission_name: str,
        module: str,
        description: str | None = None,
    ) -> int:
        permission_id = self._uow.scalar(
            "INSERT INTO sys_permission "
            "(permission_code, permission_name, module, description) "
            "VALUES ($1, $2, $3, $4) RETURNING permission_id",
            (permission_code, permission_name, module, description),
        )
        return int(permission_id)

    def get_permission_by_code(self, permission_code: str) -> Permission | None:
        row = self._query_one(
            "SELECT * FROM sys_permission WHERE permission_code = $1", (permission_code,)
        )
        return self._permission(row) if row else None

    def list_permissions(self) -> list[Permission]:
        rows = self._query("SELECT * FROM sys_permission ORDER BY permission_id")
        return [self._permission(row) for row in rows]

    def list_role_permissions(self, role_id: int) -> list[str]:
        rows = self._query(
            "SELECT p.permission_code FROM sys_role_permission rp "
            "JOIN sys_permission p ON p.permission_id = rp.permission_id "
            "WHERE rp.role_id = $1 ORDER BY p.permission_code",
            (role_id,),
        )
        return [str(row["permission_code"]) for row in rows]

    def grant_permission(self, role_id: int, permission_id: int) -> None:
        existing = self._query_one(
            "SELECT role_permission_id FROM sys_role_permission "
            "WHERE role_id = $1 AND permission_id = $2",
            (role_id, permission_id),
        )
        if existing is None:
            self._execute(
                "INSERT INTO sys_role_permission (role_id, permission_id) VALUES ($1, $2)",
                (role_id, permission_id),
            )

    def revoke_permission(self, role_id: int, permission_id: int) -> int:
        result = self._execute(
            "DELETE FROM sys_role_permission WHERE role_id = $1 AND permission_id = $2",
            (role_id, permission_id),
        )
        return int(result.affected_rows or 0)

    # -------------------------------------------------------- registration
    def insert_registration_request(
        self,
        *,
        applicant_name: str,
        desired_username: str,
        password_hash: str,
        contact: str | None,
        email: str | None,
        id_number: str | None,
        reason: str | None,
    ) -> int:
        request_id = self._uow.scalar(
            "INSERT INTO registration_request "
            "(applicant_name, id_number, desired_username, contact, email, password_hash, reason) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7) RETURNING request_id",
            (
                applicant_name,
                id_number,
                desired_username,
                contact,
                email,
                password_hash,
                reason,
            ),
        )
        return int(request_id)

    def get_registration_request(self, request_id: int) -> RegistrationRequest | None:
        row = self._query_one(
            "SELECT * FROM registration_request WHERE request_id = $1", (request_id,)
        )
        return self._registration(row) if row else None

    def pending_registration_exists(self, desired_username: str) -> bool:
        return (
            self._query_one(
                "SELECT request_id FROM registration_request "
                "WHERE desired_username = $1 AND status = 'pending'",
                (desired_username,),
            )
            is not None
        )

    def list_registration_requests(
        self,
        page: PageRequest,
        status: str | None = None,
    ) -> tuple[list[RegistrationRequest], int]:
        where = " WHERE status = $1" if status else ""
        params: tuple[Any, ...] = (status,) if status else ()
        total = int(
            self._scalar(f"SELECT COUNT(*) FROM registration_request{where}", params, 0)
        )
        rows = self._query(
            f"SELECT * FROM registration_request{where} ORDER BY request_id DESC "
            f"LIMIT {page.limit} OFFSET {page.offset}",
            params,
        )
        return [self._registration(row) for row in rows], total

    def review_registration(
        self,
        request_id: int,
        status: str,
        reviewed_by: int,
        remark: str | None,
    ) -> int:
        result = self._execute(
            "UPDATE registration_request SET status = $1, reviewed_by = $2, "
            "reviewed_at = CURRENT_TIMESTAMP, review_remark = $3 WHERE request_id = $4",
            (status, reviewed_by, remark, request_id),
        )
        return int(result.affected_rows or 0)

    # ------------------------------------------------------- role requests
    def insert_role_request(
        self,
        account_id: int,
        role_id: int,
        reason: str | None,
    ) -> int:
        request_id = self._uow.scalar(
            "INSERT INTO role_request (account_id, role_id, reason) "
            "VALUES ($1, $2, $3) RETURNING request_id",
            (account_id, role_id, reason),
        )
        return int(request_id)

    def get_role_request(self, request_id: int) -> RoleRequest | None:
        row = self._query_one(
            "SELECT rr.*, r.role_code FROM role_request rr "
            "JOIN sys_role r ON r.role_id = rr.role_id WHERE rr.request_id = $1",
            (request_id,),
        )
        return self._role_request(row) if row else None

    def pending_role_request_exists(self, account_id: int, role_id: int) -> bool:
        return (
            self._query_one(
                "SELECT request_id FROM role_request WHERE account_id = $1 "
                "AND role_id = $2 AND status = 'pending'",
                (account_id, role_id),
            )
            is not None
        )

    def list_role_requests(
        self,
        page: PageRequest,
        status: str | None = None,
    ) -> tuple[list[RoleRequest], int]:
        where = " WHERE rr.status = $1" if status else ""
        params: tuple[Any, ...] = (status,) if status else ()
        total = int(
            self._scalar(f"SELECT COUNT(*) FROM role_request rr{where}", params, 0)
        )
        rows = self._query(
            "SELECT rr.*, r.role_code FROM role_request rr "
            f"JOIN sys_role r ON r.role_id = rr.role_id{where} ORDER BY rr.request_id DESC "
            f"LIMIT {page.limit} OFFSET {page.offset}",
            params,
        )
        return [self._role_request(row) for row in rows], total

    def review_role_request(
        self,
        request_id: int,
        status: str,
        reviewed_by: int,
        remark: str | None,
    ) -> int:
        result = self._execute(
            "UPDATE role_request SET status = $1, reviewed_by = $2, "
            "reviewed_at = CURRENT_TIMESTAMP, review_remark = $3 WHERE request_id = $4",
            (status, reviewed_by, remark, request_id),
        )
        return int(result.affected_rows or 0)

    # ------------------------------------------------------------- mapping
    @staticmethod
    def _person(row: dict[str, Any]) -> Person:
        return Person(
            person_id=int(row["person_id"]),
            full_name=str(row["full_name"]),
            gender=row.get("gender"),
            birth_date=to_date(row.get("birth_date")),
            phone=row.get("phone"),
            email=row.get("email"),
            id_number=row.get("id_number"),
            status=str(row["status"]),
            created_at=to_datetime(row.get("created_at")),
            updated_at=to_datetime(row.get("updated_at")),
        )

    @staticmethod
    def _account(row: dict[str, Any]) -> UserAccount:
        return UserAccount(
            account_id=int(row["account_id"]),
            person_id=int(row["person_id"]),
            username=str(row["username"]),
            password_hash=str(row["password_hash"]),
            status=str(row["status"]),
            created_at=to_datetime(row.get("created_at")),
            last_login_at=to_datetime(row.get("last_login_at")),
            updated_at=to_datetime(row.get("updated_at")),
        )

    @classmethod
    def _account_with_person(cls, row: dict[str, Any]) -> AccountWithPerson:
        account = UserAccount(
            account_id=int(row["account_id"]),
            person_id=int(row["person_id"]),
            username=str(row["username"]),
            password_hash=str(row["password_hash"]),
            status=str(row["status"]),
            created_at=to_datetime(row.get("account_created_at")),
            last_login_at=to_datetime(row.get("last_login_at")),
            updated_at=to_datetime(row.get("account_updated_at")),
        )
        person = Person(
            person_id=int(row["person_id"]),
            full_name=str(row["full_name"]),
            gender=row.get("gender"),
            birth_date=to_date(row.get("birth_date")),
            phone=row.get("phone"),
            email=row.get("email"),
            id_number=row.get("id_number"),
            status=str(row["person_status"]),
            created_at=to_datetime(row.get("person_created_at")),
            updated_at=to_datetime(row.get("person_updated_at")),
        )
        return AccountWithPerson(account=account, person=person)

    @staticmethod
    def _role(row: dict[str, Any]) -> Role:
        return Role(
            role_id=int(row["role_id"]),
            role_code=str(row["role_code"]),
            role_name=str(row["role_name"]),
            description=row.get("description"),
            builtin=to_bool(row.get("builtin")),
            status=str(row["status"]),
            created_at=to_datetime(row.get("created_at")),
            updated_at=to_datetime(row.get("updated_at")),
        )

    @staticmethod
    def _permission(row: dict[str, Any]) -> Permission:
        return Permission(
            permission_id=int(row["permission_id"]),
            permission_code=str(row["permission_code"]),
            permission_name=str(row["permission_name"]),
            module=str(row["module"]),
            description=row.get("description"),
            created_at=to_datetime(row.get("created_at")),
        )

    @staticmethod
    def _registration(row: dict[str, Any]) -> RegistrationRequest:
        return RegistrationRequest(
            request_id=int(row["request_id"]),
            applicant_name=str(row["applicant_name"]),
            id_number=row.get("id_number"),
            desired_username=str(row["desired_username"]),
            contact=row.get("contact"),
            email=row.get("email"),
            password_hash=str(row["password_hash"]),
            reason=row.get("reason"),
            status=str(row["status"]),
            submitted_at=to_datetime(row.get("submitted_at")),
            reviewed_by=int(row["reviewed_by"]) if row.get("reviewed_by") is not None else None,
            reviewed_at=to_datetime(row.get("reviewed_at")),
            review_remark=row.get("review_remark"),
        )

    @staticmethod
    def _role_request(row: dict[str, Any]) -> RoleRequest:
        return RoleRequest(
            request_id=int(row["request_id"]),
            account_id=int(row["account_id"]),
            role_id=int(row["role_id"]),
            reason=row.get("reason"),
            status=str(row["status"]),
            submitted_at=to_datetime(row.get("submitted_at")),
            reviewed_by=int(row["reviewed_by"]) if row.get("reviewed_by") is not None else None,
            reviewed_at=to_datetime(row.get("reviewed_at")),
            review_remark=row.get("review_remark"),
            role_code=row.get("role_code"),
        )
