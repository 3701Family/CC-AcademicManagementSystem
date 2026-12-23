"""管理员门面。"""

from __future__ import annotations

from academic_backend.application.admin.service import AdminService
from academic_backend.interfaces.dto.common import OperationResult, PageResult
from academic_backend.interfaces.dto.identity import (
    AccountAccessDTO,
    AccountQueryRequest,
    AccountStatusRequest,
    AuditLogDTO,
    AuditQueryRequest,
    CreateAccountRequest,
    CreatePersonRequest,
    CreateRoleRequest,
    GrantPermissionRequest,
    GrantRoleRequest,
    PermissionDTO,
    PersonDTO,
    PersonQueryRequest,
    RegistrationQueryRequest,
    RegistrationRequestDTO,
    RegistrationReviewRequest,
    ResetPasswordRequest,
    RoleDTO,
    RoleRequestDTO,
    RoleRequestQueryRequest,
    RoleRequestReviewRequest,
    UpdatePersonRequest,
)


class AdminFacade:
    def __init__(self, service: AdminService) -> None:
        self._service = service

    # ---------------------------------------------------------------- persons
    def create_person(self, token: str, request: CreatePersonRequest) -> OperationResult:
        return self._service.create_person(token, request)

    def update_person(self, token: str, request: UpdatePersonRequest) -> OperationResult:
        return self._service.update_person(token, request)

    def list_persons(self, token: str, request: PersonQueryRequest) -> PageResult[PersonDTO]:
        return self._service.list_persons(token, request)

    def get_person(self, token: str, person_id: int) -> PersonDTO:
        return self._service.get_person(token, person_id)

    # --------------------------------------------------------------- accounts
    def create_account(self, token: str, request: CreateAccountRequest) -> OperationResult:
        return self._service.create_account(token, request)

    def list_accounts(self, token: str, request: AccountQueryRequest) -> PageResult:
        return self._service.list_accounts(token, request)

    def get_account_access(self, token: str, account_id: int) -> AccountAccessDTO:
        return self._service.get_account_access(token, account_id)

    def set_account_status(
        self, token: str, request: AccountStatusRequest
    ) -> OperationResult:
        return self._service.set_account_status(token, request)

    def reset_password(self, token: str, request: ResetPasswordRequest) -> OperationResult:
        return self._service.reset_password(token, request)

    # ------------------------------------------------------------------ roles
    def create_role(self, token: str, request: CreateRoleRequest) -> OperationResult:
        return self._service.create_role(token, request)

    def list_roles(self, token: str) -> list[RoleDTO]:
        return self._service.list_roles(token)

    def list_permissions(self, token: str) -> list[PermissionDTO]:
        return self._service.list_permissions(token)

    def grant_role(self, token: str, request: GrantRoleRequest) -> OperationResult:
        return self._service.grant_role(token, request)

    def revoke_role(self, token: str, request: GrantRoleRequest) -> OperationResult:
        return self._service.revoke_role(token, request)

    def grant_permission(self, token: str, request: GrantPermissionRequest) -> OperationResult:
        return self._service.grant_permission(token, request)

    def revoke_permission(self, token: str, request: GrantPermissionRequest) -> OperationResult:
        return self._service.revoke_permission(token, request)

    # --------------------------------------------------------------- requests
    def list_registration_requests(
        self, token: str, request: RegistrationQueryRequest
    ) -> PageResult[RegistrationRequestDTO]:
        return self._service.list_registration_requests(token, request)

    def review_registration(
        self, token: str, request: RegistrationReviewRequest
    ) -> OperationResult:
        return self._service.review_registration(token, request)

    def list_role_requests(
        self, token: str, request: RoleRequestQueryRequest
    ) -> PageResult[RoleRequestDTO]:
        return self._service.list_role_requests(token, request)

    def review_role_request(
        self, token: str, request: RoleRequestReviewRequest
    ) -> OperationResult:
        return self._service.review_role_request(token, request)

    # ---------------------------------------------------------------- audit
    def list_audit(self, token: str, request: AuditQueryRequest) -> PageResult[AuditLogDTO]:
        return self._service.list_audit(token, request)
