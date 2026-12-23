"""认证门面。"""

from __future__ import annotations

from academic_backend.application.auth.service import AuthService
from academic_backend.interfaces.dto.common import OperationResult
from academic_backend.interfaces.dto.identity import (
    ChangePasswordRequest,
    LoginRequest,
    LoginResult,
    PermissionView,
    RegistrationSubmitRequest,
    RoleRequestSubmitRequest,
    SessionInfo,
)


class AuthFacade:
    def __init__(self, service: AuthService) -> None:
        self._service = service

    def login(self, request: LoginRequest) -> LoginResult:
        return self._service.login(request)

    def logout(self, token: str) -> OperationResult:
        return self._service.logout(token)

    def current_user(self, token: str) -> SessionInfo:
        return self._service.current_session(token)

    def change_password(self, token: str, request: ChangePasswordRequest) -> OperationResult:
        return self._service.change_password(token, request)

    def get_permissions(self, token: str) -> PermissionView:
        return self._service.get_permissions(token)

    def submit_registration(self, request: RegistrationSubmitRequest) -> OperationResult:
        return self._service.submit_registration(request)

    def submit_role_request(
        self, token: str, request: RoleRequestSubmitRequest
    ) -> OperationResult:
        return self._service.submit_role_request(token, request)
