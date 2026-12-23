"""认证与登录会话应用服务。"""

from __future__ import annotations

from academic_backend.domain.identity import rules as identity_rules
from academic_backend.infrastructure.audit import AuditService
from academic_backend.infrastructure.repositories.identity import IdentityRepository
from academic_backend.infrastructure.security.password import PasswordHasher
from academic_backend.infrastructure.security.rbac import AuthPrincipal, PermissionCode
from academic_backend.infrastructure.security.session import AuthSessionStore
from academic_backend.infrastructure.unit_of_work import UnitOfWork, UnitOfWorkFactory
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
from academic_backend.interfaces.errors import (
    AuthenticationError,
    BusinessRuleError,
    ConflictError,
    NotFoundError,
    ValidationError,
)


class AuthService:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        session_store: AuthSessionStore,
        password_hasher: PasswordHasher,
        audit_service: AuditService,
    ) -> None:
        self._uow = uow_factory
        self._sessions = session_store
        self._passwords = password_hasher
        self._audit = audit_service

    # ---------------------------------------------------------------- login
    def login(self, request: LoginRequest) -> LoginResult:
        username = identity_rules.normalize_username(request.username)
        if not username or not request.password:
            raise ValidationError("用户名和口令不能为空")
        if len(request.client_name) > 100:
            raise ValidationError("client_name 不能超过 100 个字符")

        failure_reason: str | None = None
        account_id: int | None = None
        roles: tuple[str, ...] = ()
        permissions: tuple[str, ...] = ()

        with self._uow.write() as uow:
            repo = IdentityRepository(uow)
            record = repo.get_account_with_person_by_username(username)
            if record is None:
                self._passwords.verify_dummy(request.password)
                failure_reason = "user_not_found"
            elif not self._passwords.verify(request.password, record.account.password_hash):
                failure_reason = "bad_password"
            else:
                status_check = identity_rules.can_login(
                    record.account.status, record.person.status
                )
                if not status_check.allowed:
                    failure_reason = "account_unavailable"
                else:
                    account_id = record.account.account_id
                    repo.update_last_login(account_id)
                    roles = tuple(role.role_code for role in repo.list_account_roles(account_id))
                    permissions = tuple(repo.list_account_permissions(account_id))
                    self._audit.record(
                        uow,
                        action="auth.login",
                        actor_username=username,
                        target_type="account",
                        target_id=account_id,
                        detail={"client_name": request.client_name},
                        client_name=request.client_name,
                    )

            if failure_reason is not None:
                self._audit.record(
                    uow,
                    action="auth.login",
                    actor_username=username,
                    target_type="account",
                    result="failed",
                    detail={"reason": failure_reason, "client_name": request.client_name},
                    client_name=request.client_name,
                )

        if failure_reason is not None or account_id is None:
            raise AuthenticationError("用户名或密码错误")

        session = self._sessions.create(account_id, username, roles)
        return LoginResult(
            session_token=session.token,
            account_id=account_id,
            username=username,
            person_id=int(record.person.person_id),
            roles=roles,
            permissions=permissions,
            expires_at=session.expires_at,
        )

    # --------------------------------------------------------- authentication
    def authenticate(self, token: str) -> AuthPrincipal:
        session = self._sessions.get(token)
        with self._uow.read() as uow:
            repo = IdentityRepository(uow)
            record = repo.get_account_with_person(session.account_id)
            if record is None:
                invalid = True
                roles: tuple[str, ...] = ()
                permissions: tuple[str, ...] = ()
            else:
                check = identity_rules.can_login(record.account.status, record.person.status)
                invalid = not check.allowed
                roles = tuple(role.role_code for role in repo.list_account_roles(session.account_id))
                permissions = tuple(repo.list_account_permissions(session.account_id))
        if invalid or record is None:
            self._sessions.revoke(token)
            raise AuthenticationError("登录会话已失效")
        return AuthPrincipal(
            account_id=session.account_id,
            username=record.account.username,
            person_id=record.person.person_id,
            role_codes=roles,
            permissions=frozenset(permissions),
            expires_at=session.expires_at,
        )

    def logout(self, token: str) -> OperationResult:
        principal = self.authenticate(token)
        with self._uow.write() as uow:
            audit_id = self._audit.record(
                uow,
                action="auth.logout",
                actor=principal,
                target_type="account",
                target_id=principal.account_id,
            )
        self._sessions.revoke(token)
        return OperationResult(
            operation="auth.logout",
            resource_type="account",
            resource_id=principal.account_id,
            status="success",
            audit_id=audit_id,
            message="已退出登录",
        )

    def current_session(self, token: str) -> SessionInfo:
        principal = self.authenticate(token)
        return SessionInfo(
            account_id=principal.account_id,
            username=principal.username,
            person_id=principal.person_id,
            roles=principal.role_codes,
            permissions=tuple(sorted(principal.permissions)),
            expires_at=principal.expires_at,
        )

    def get_permissions(self, token: str) -> PermissionView:
        principal = self.authenticate(token)
        return PermissionView(
            roles=principal.role_codes,
            permissions=tuple(sorted(principal.permissions)),
        )

    # --------------------------------------------------------- password
    def change_password(self, token: str, request: ChangePasswordRequest) -> OperationResult:
        principal = self.authenticate(token)
        policy = identity_rules.validate_password(request.new_password)
        if not policy.allowed:
            raise ValidationError(policy.reason)
        with self._uow.write() as uow:
            repo = IdentityRepository(uow)
            account = repo.get_account(principal.account_id)
            if account is None:
                raise NotFoundError("账号不存在")
            if not self._passwords.verify(request.old_password, account.password_hash):
                raise ValidationError("原口令不正确")
            repo.update_password(principal.account_id, self._passwords.hash(request.new_password))
            audit_id = self._audit.record(
                uow,
                action="auth.password_change",
                actor=principal,
                target_type="account",
                target_id=principal.account_id,
            )
        self._sessions.revoke_account(principal.account_id)
        return OperationResult(
            operation="auth.change_password",
            resource_type="account",
            resource_id=principal.account_id,
            status="success",
            audit_id=audit_id,
            message="口令已修改，请重新登录",
        )

    # ---------------------------------------------------- self registration
    def submit_registration(self, request: RegistrationSubmitRequest) -> OperationResult:
        username = identity_rules.normalize_username(request.desired_username)
        username_check = identity_rules.validate_username(username)
        if not username_check.allowed:
            raise ValidationError(username_check.reason)
        password_check = identity_rules.validate_password(request.password)
        if not password_check.allowed:
            raise ValidationError(password_check.reason)
        if not request.applicant_name.strip():
            raise ValidationError("申请人姓名不能为空")
        password_hash = self._passwords.hash(request.password)

        with self._uow.write() as uow:
            config_row = uow.query_one(
                "SELECT config_value FROM system_config WHERE config_key = $1",
                ("academic.allow_self_registration",),
            )
            if config_row is not None and str(config_row.get("config_value", "")).lower() not in {
                "true",
                "1",
                "yes",
                "on",
            }:
                raise BusinessRuleError("当前未开放自助注册")
            repo = IdentityRepository(uow)
            if repo.account_exists_username(username):
                raise ConflictError("用户名已被使用")
            if repo.pending_registration_exists(username):
                raise ConflictError("该用户名已有待审核申请")
            request_id = repo.insert_registration_request(
                applicant_name=request.applicant_name.strip(),
                desired_username=username,
                password_hash=password_hash,
                contact=request.contact,
                email=request.email,
                id_number=request.id_number,
                reason=request.reason or None,
            )
            audit_id = self._audit.record(
                uow,
                action="identity.registration.submit",
                actor_username="anonymous",
                target_type="registration_request",
                target_id=request_id,
                detail={"desired_username": username},
            )
        return OperationResult(
            operation="identity.registration.submit",
            resource_type="registration_request",
            resource_id=request_id,
            status="pending",
            audit_id=audit_id,
            message="注册申请已提交，等待审核",
        )

    # ------------------------------------------------------- role request
    def submit_role_request(
        self, token: str, request: RoleRequestSubmitRequest
    ) -> OperationResult:
        principal = self.authenticate(token)
        role_code = identity_rules.normalize_role_code(request.role_code)
        with self._uow.write() as uow:
            repo = IdentityRepository(uow)
            role = repo.get_role_by_code(role_code)
            if role is None or role.status != identity_rules.STATUS_ACTIVE:
                raise NotFoundError("角色不存在或不可用")
            if repo.has_active_role(principal.account_id, role_code):
                raise ConflictError("账号已拥有该角色")
            if repo.pending_role_request_exists(principal.account_id, role.role_id):
                raise ConflictError("该角色已有待审核申请")
            request_id = repo.insert_role_request(
                principal.account_id, role.role_id, request.reason or None
            )
            audit_id = self._audit.record(
                uow,
                action="identity.role_request.submit",
                actor=principal,
                target_type="role_request",
                target_id=request_id,
                detail={"role_code": role_code},
            )
        return OperationResult(
            operation="identity.role_request.submit",
            resource_type="role_request",
            resource_id=request_id,
            status="pending",
            audit_id=audit_id,
            message="角色申请已提交，等待审核",
        )
