"""身份与权限只读查询服务。"""

from __future__ import annotations

from academic_backend.infrastructure.query_services.base import BaseQueryService
from academic_backend.infrastructure.repositories.audit import AuditRepository
from academic_backend.infrastructure.repositories.identity import IdentityRepository
from academic_backend.interfaces.dto.common import PageResult
from academic_backend.interfaces.dto.identity import (
    AccountAccessDTO,
    AccountDTO,
    AccountQueryRequest,
    AuditLogDTO,
    AuditQueryRequest,
    PermissionDTO,
    PersonDTO,
    PersonQueryRequest,
    RegistrationQueryRequest,
    RegistrationRequestDTO,
    RoleDTO,
    RoleRequestDTO,
    RoleRequestQueryRequest,
)
from academic_backend.interfaces.errors import NotFoundError


class IdentityQueryService(BaseQueryService):
    def list_persons(self, request: PersonQueryRequest) -> PageResult[PersonDTO]:
        repo = IdentityRepository(self._uow)
        items, total = repo.list_persons(request.page, request.keyword, request.status)
        return PageResult.of([PersonDTO.from_entity(item) for item in items], total, request.page)

    def get_person(self, person_id: int) -> PersonDTO:
        person = IdentityRepository(self._uow).get_person(person_id)
        if person is None:
            raise NotFoundError("人员不存在", {"person_id": person_id})
        return PersonDTO.from_entity(person)

    def list_accounts(self, request: AccountQueryRequest) -> PageResult[AccountDTO]:
        repo = IdentityRepository(self._uow)
        items, total = repo.list_accounts(request.page, request.keyword, request.status)
        return PageResult.of([AccountDTO.from_entity(item) for item in items], total, request.page)

    def get_account_access(self, account_id: int) -> AccountAccessDTO:
        repo = IdentityRepository(self._uow)
        if repo.get_account(account_id) is None:
            raise NotFoundError("账号不存在", {"account_id": account_id})
        roles = repo.list_account_roles(account_id)
        permissions = repo.list_account_permissions(account_id)
        return AccountAccessDTO(
            account_id=account_id,
            roles=tuple(role.role_code for role in roles),
            permissions=tuple(permissions),
        )

    def list_roles(self) -> list[RoleDTO]:
        return [
            RoleDTO.from_entity(role) for role in IdentityRepository(self._uow).list_roles()
        ]

    def list_permissions(self) -> list[PermissionDTO]:
        return [
            PermissionDTO.from_entity(permission)
            for permission in IdentityRepository(self._uow).list_permissions()
        ]

    def list_registration_requests(
        self, request: RegistrationQueryRequest
    ) -> PageResult[RegistrationRequestDTO]:
        repo = IdentityRepository(self._uow)
        items, total = repo.list_registration_requests(request.page, request.status)
        return PageResult.of(
            [RegistrationRequestDTO.from_entity(item) for item in items], total, request.page
        )

    def list_role_requests(
        self, request: RoleRequestQueryRequest
    ) -> PageResult[RoleRequestDTO]:
        repo = IdentityRepository(self._uow)
        items, total = repo.list_role_requests(request.page, request.status)
        return PageResult.of([RoleRequestDTO.from_entity(item) for item in items], total, request.page)

    def list_audit(self, request: AuditQueryRequest) -> PageResult[AuditLogDTO]:
        items, total = AuditRepository(self._uow).list(
            request.page,
            actor_username=request.actor_username,
            action=request.action,
            target_type=request.target_type,
            result=request.result,
            date_from=request.date_from,
            date_to=request.date_to,
        )
        return PageResult.of([AuditLogDTO.from_entity(item) for item in items], total, request.page)
