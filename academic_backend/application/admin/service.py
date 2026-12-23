"""管理员应用服务：人员、账号、角色、申请审核与审计。"""

from __future__ import annotations

from academic_backend.application.auth.service import AuthService
from academic_backend.config.settings import AppConfig
from academic_backend.domain.identity import rules as identity_rules
from academic_backend.infrastructure.audit import AuditService
from academic_backend.infrastructure.query_services.identity_queries import IdentityQueryService
from academic_backend.infrastructure.repositories.identity import IdentityRepository
from academic_backend.infrastructure.security.idempotency import (
    IdempotencyStore,
    request_fingerprint,
)
from academic_backend.infrastructure.security.password import PasswordHasher
from academic_backend.infrastructure.security.rbac import (
    AuthPrincipal,
    Authorizer,
    PermissionCode,
)
from academic_backend.infrastructure.security.session import AuthSessionStore
from academic_backend.infrastructure.unit_of_work import UnitOfWorkFactory
from academic_backend.interfaces.dto.common import OperationResult, PageRequest, PageResult
from academic_backend.interfaces.dto.identity import (
    AccountAccessDTO,
    AccountQueryRequest,
    AccountStatusRequest,
    AuditQueryRequest,
    AuditLogDTO,
    CreateAccountRequest,
    CreatePersonRequest,
    CreateRoleRequest,
    GrantPermissionRequest,
    GrantRoleRequest,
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
from academic_backend.interfaces.errors import (
    BusinessRuleError,
    ConflictError,
    NotFoundError,
    ValidationError,
)


class AdminService:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        auth_service: AuthService,
        audit_service: AuditService,
        password_hasher: PasswordHasher,
        session_store: AuthSessionStore,
        config: AppConfig,
    ) -> None:
        self._uow = uow_factory
        self._auth = auth_service
        self._audit = audit_service
        self._passwords = password_hasher
        self._sessions = session_store
        self._config = config

    # ---------------------------------------------------------------- helpers
    def _principal(self, token: str, permission: str) -> AuthPrincipal:
        principal = self._auth.authenticate(token)
        Authorizer.require(principal, permission)
        return principal

    def _page(self, page: PageRequest) -> PageRequest:
        if page.page_size > self._config.max_page_size:
            raise ValidationError(f"page_size 不能超过 {self._config.max_page_size}")
        return page

    @staticmethod
    def _role_codes(repo: IdentityRepository, account_id: int) -> tuple[str, ...]:
        return tuple(role.role_code for role in repo.list_account_roles(account_id))

    # ---------------------------------------------------------------- persons
    def create_person(self, token: str, request: CreatePersonRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.PERSON_MANAGE)
        if not request.full_name.strip():
            raise ValidationError("姓名不能为空")
        with self._uow.write() as uow:
            repo = IdentityRepository(uow)
            person_id = repo.insert_person(
                full_name=request.full_name.strip(),
                gender=request.gender,
                birth_date=request.birth_date,
                phone=request.phone,
                email=request.email,
                id_number=request.id_number,
            )
            audit_id = self._audit.record(
                uow,
                action="identity.person.create",
                actor=principal,
                target_type="person",
                target_id=person_id,
                detail={"full_name": request.full_name.strip()},
            )
        return OperationResult(
            operation="identity.person.create",
            resource_type="person",
            resource_id=person_id,
            status="created",
            audit_id=audit_id,
        )

    def update_person(self, token: str, request: UpdatePersonRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.PERSON_MANAGE)
        if not request.full_name.strip():
            raise ValidationError("姓名不能为空")
        with self._uow.write() as uow:
            repo = IdentityRepository(uow)
            if repo.get_person(request.person_id) is None:
                raise NotFoundError("人员不存在", {"person_id": request.person_id})
            repo.update_person(
                request.person_id,
                full_name=request.full_name.strip(),
                gender=request.gender,
                birth_date=request.birth_date,
                phone=request.phone,
                email=request.email,
                id_number=request.id_number,
            )
            audit_id = self._audit.record(
                uow,
                action="identity.person.update",
                actor=principal,
                target_type="person",
                target_id=request.person_id,
            )
        return OperationResult(
            operation="identity.person.update",
            resource_type="person",
            resource_id=request.person_id,
            status="updated",
            audit_id=audit_id,
        )

    def list_persons(self, token: str, request: PersonQueryRequest) -> PageResult[PersonDTO]:
        principal = self._principal(token, PermissionCode.PERSON_MANAGE)
        self._page(request.page)
        with self._uow.read() as uow:
            return IdentityQueryService(uow).list_persons(request)

    def get_person(self, token: str, person_id: int) -> PersonDTO:
        principal = self._principal(token, PermissionCode.PERSON_MANAGE)
        with self._uow.read() as uow:
            return IdentityQueryService(uow).get_person(person_id)

    # --------------------------------------------------------------- accounts
    def create_account(self, token: str, request: CreateAccountRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.ACCOUNT_MANAGE)
        username = identity_rules.normalize_username(request.username)
        username_check = identity_rules.validate_username(username)
        if not username_check.allowed:
            raise ValidationError(username_check.reason)
        password_check = identity_rules.validate_password(request.password)
        if not password_check.allowed:
            raise ValidationError(password_check.reason)
        password_hash = self._passwords.hash(request.password)
        with self._uow.write() as uow:
            repo = IdentityRepository(uow)
            person = repo.get_person(request.person_id)
            if person is None:
                raise NotFoundError("人员不存在", {"person_id": request.person_id})
            if repo.get_account_by_person(request.person_id) is not None:
                raise ConflictError("该人员已拥有账号")
            if repo.account_exists_username(username):
                raise ConflictError("用户名已被使用")
            account_id = repo.insert_account(request.person_id, username, password_hash)
            roles = []
            for code in request.role_codes:
                role_code = identity_rules.normalize_role_code(code)
                role = repo.get_role_by_code(role_code)
                if role is None or role.status != identity_rules.STATUS_ACTIVE:
                    raise NotFoundError("角色不存在或不可用", {"role_code": role_code})
                repo.assign_role(account_id, role.role_id, principal.account_id)
                roles.append(role.role_code)
            audit_id = self._audit.record(
                uow,
                action="identity.account.create",
                actor=principal,
                target_type="account",
                target_id=account_id,
                detail={"username": username, "person_id": request.person_id, "roles": roles},
            )
        return OperationResult(
            operation="identity.account.create",
            resource_type="account",
            resource_id=account_id,
            status="created",
            audit_id=audit_id,
            data={"username": username, "roles": roles},
        )

    def list_accounts(self, token: str, request: AccountQueryRequest) -> PageResult:
        principal = self._principal(token, PermissionCode.ACCOUNT_MANAGE)
        self._page(request.page)
        with self._uow.read() as uow:
            return IdentityQueryService(uow).list_accounts(request)

    def get_account_access(self, token: str, account_id: int) -> AccountAccessDTO:
        principal = self._principal(token, PermissionCode.ACCOUNT_MANAGE)
        with self._uow.read() as uow:
            return IdentityQueryService(uow).get_account_access(account_id)

    def set_account_status(
        self, token: str, request: AccountStatusRequest
    ) -> OperationResult:
        principal = self._principal(token, PermissionCode.ACCOUNT_MANAGE)
        with self._uow.write() as uow:
            repo = IdentityRepository(uow)
            account = repo.get_account(request.account_id)
            if account is None:
                raise NotFoundError("账号不存在", {"account_id": request.account_id})
            if not request.enabled:
                check = identity_rules.can_disable_account(
                    is_self=principal.account_id == request.account_id,
                    target_is_admin=repo.has_active_role(request.account_id, "admin"),
                    active_admin_count=repo.count_active_admins(),
                )
                if not check.allowed:
                    raise BusinessRuleError(check.reason)
            target_status = "active" if request.enabled else "disabled"
            repo.set_account_status(request.account_id, target_status)
            audit_id = self._audit.record(
                uow,
                action="identity.account.enable" if request.enabled else "identity.account.disable",
                actor=principal,
                target_type="account",
                target_id=request.account_id,
                detail={"username": account.username},
            )
        if not request.enabled:
            self._sessions.revoke_account(request.account_id)
        return OperationResult(
            operation="identity.account.enable" if request.enabled else "identity.account.disable",
            resource_type="account",
            resource_id=request.account_id,
            status="updated",
            audit_id=audit_id,
        )

    def reset_password(self, token: str, request: ResetPasswordRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.ACCOUNT_MANAGE)
        policy = identity_rules.validate_password(request.new_password)
        if not policy.allowed:
            raise ValidationError(policy.reason)
        password_hash = self._passwords.hash(request.new_password)
        with self._uow.write() as uow:
            repo = IdentityRepository(uow)
            if repo.get_account(request.account_id) is None:
                raise NotFoundError("账号不存在", {"account_id": request.account_id})
            repo.update_password(request.account_id, password_hash)
            audit_id = self._audit.record(
                uow,
                action="identity.account.reset_password",
                actor=principal,
                target_type="account",
                target_id=request.account_id,
            )
        self._sessions.revoke_account(request.account_id)
        return OperationResult(
            operation="identity.account.reset_password",
            resource_type="account",
            resource_id=request.account_id,
            status="updated",
            audit_id=audit_id,
        )

    # ------------------------------------------------------------------ roles
    def create_role(self, token: str, request: CreateRoleRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.ROLE_MANAGE)
        role_code = identity_rules.normalize_role_code(request.role_code)
        code_check = identity_rules.validate_role_code(role_code)
        if not code_check.allowed:
            raise ValidationError(code_check.reason)
        if not request.role_name.strip():
            raise ValidationError("角色名称不能为空")
        with self._uow.write() as uow:
            repo = IdentityRepository(uow)
            if repo.get_role_by_code(role_code) is not None:
                raise ConflictError("角色编码已存在")
            role_id = repo.insert_role(role_code, request.role_name.strip(), request.description)
            audit_id = self._audit.record(
                uow,
                action="identity.role.create",
                actor=principal,
                target_type="role",
                target_id=role_id,
                detail={"role_code": role_code},
            )
        return OperationResult(
            operation="identity.role.create",
            resource_type="role",
            resource_id=role_id,
            status="created",
            audit_id=audit_id,
        )

    def list_roles(self, token: str) -> list[RoleDTO]:
        principal = self._principal(token, PermissionCode.ROLE_MANAGE)
        with self._uow.read() as uow:
            return IdentityQueryService(uow).list_roles()

    def list_permissions(self, token: str) -> list:
        principal = self._principal(token, PermissionCode.ROLE_MANAGE)
        with self._uow.read() as uow:
            return IdentityQueryService(uow).list_permissions()

    def grant_role(self, token: str, request: GrantRoleRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.ROLE_MANAGE)
        role_code = identity_rules.normalize_role_code(request.role_code)
        with self._uow.write() as uow:
            repo = IdentityRepository(uow)
            account = repo.get_account(request.account_id)
            if account is None:
                raise NotFoundError("账号不存在", {"account_id": request.account_id})
            role = repo.get_role_by_code(role_code)
            if role is None or role.status != identity_rules.STATUS_ACTIVE:
                raise NotFoundError("角色不存在或不可用", {"role_code": role_code})
            repo.assign_role(request.account_id, role.role_id, principal.account_id)
            audit_id = self._audit.record(
                uow,
                action="identity.role.grant",
                actor=principal,
                target_type="account",
                target_id=request.account_id,
                detail={"role_code": role_code},
            )
        return OperationResult(
            operation="identity.role.grant",
            resource_type="account",
            resource_id=request.account_id,
            status="updated",
            audit_id=audit_id,
        )

    def revoke_role(self, token: str, request: GrantRoleRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.ROLE_MANAGE)
        role_code = identity_rules.normalize_role_code(request.role_code)
        with self._uow.write() as uow:
            repo = IdentityRepository(uow)
            if repo.get_account(request.account_id) is None:
                raise NotFoundError("账号不存在", {"account_id": request.account_id})
            role = repo.get_role_by_code(role_code)
            if role is None:
                raise NotFoundError("角色不存在", {"role_code": role_code})
            if not repo.has_active_role(request.account_id, role_code):
                raise BusinessRuleError("账号未拥有该角色")
            if role_code == "admin" and repo.count_active_admins() <= 1:
                raise BusinessRuleError("不能移除最后一个有效管理员")
            repo.revoke_role(request.account_id, role.role_id, principal.account_id)
            audit_id = self._audit.record(
                uow,
                action="identity.role.revoke",
                actor=principal,
                target_type="account",
                target_id=request.account_id,
                detail={"role_code": role_code},
            )
        return OperationResult(
            operation="identity.role.revoke",
            resource_type="account",
            resource_id=request.account_id,
            status="updated",
            audit_id=audit_id,
        )

    def grant_permission(
        self, token: str, request: GrantPermissionRequest
    ) -> OperationResult:
        principal = self._principal(token, PermissionCode.ROLE_MANAGE)
        role_code = identity_rules.normalize_role_code(request.role_code)
        with self._uow.write() as uow:
            repo = IdentityRepository(uow)
            role = repo.get_role_by_code(role_code)
            if role is None:
                raise NotFoundError("角色不存在", {"role_code": role_code})
            check = identity_rules.can_modify_role_permissions(role_code)
            if not check.allowed:
                raise BusinessRuleError(check.reason)
            permission = repo.get_permission_by_code(request.permission_code)
            if permission is None:
                raise NotFoundError("权限不存在", {"permission_code": request.permission_code})
            repo.grant_permission(role.role_id, permission.permission_id)
            audit_id = self._audit.record(
                uow,
                action="identity.permission.grant",
                actor=principal,
                target_type="role",
                target_id=role.role_id,
                detail={"role_code": role_code, "permission_code": request.permission_code},
            )
        return OperationResult(
            operation="identity.permission.grant",
            resource_type="role",
            resource_id=role.role_id,
            status="updated",
            audit_id=audit_id,
        )

    def revoke_permission(
        self, token: str, request: GrantPermissionRequest
    ) -> OperationResult:
        principal = self._principal(token, PermissionCode.ROLE_MANAGE)
        role_code = identity_rules.normalize_role_code(request.role_code)
        with self._uow.write() as uow:
            repo = IdentityRepository(uow)
            role = repo.get_role_by_code(role_code)
            if role is None:
                raise NotFoundError("角色不存在", {"role_code": role_code})
            check = identity_rules.can_modify_role_permissions(role_code)
            if not check.allowed:
                raise BusinessRuleError(check.reason)
            permission = repo.get_permission_by_code(request.permission_code)
            if permission is None:
                raise NotFoundError("权限不存在", {"permission_code": request.permission_code})
            repo.revoke_permission(role.role_id, permission.permission_id)
            audit_id = self._audit.record(
                uow,
                action="identity.permission.revoke",
                actor=principal,
                target_type="role",
                target_id=role.role_id,
                detail={"role_code": role_code, "permission_code": request.permission_code},
            )
        return OperationResult(
            operation="identity.permission.revoke",
            resource_type="role",
            resource_id=role.role_id,
            status="updated",
            audit_id=audit_id,
        )

    # -------------------------------------------------------------- requests
    def list_registration_requests(
        self, token: str, request: RegistrationQueryRequest
    ) -> PageResult[RegistrationRequestDTO]:
        principal = self._principal(token, PermissionCode.REQUEST_REVIEW)
        self._page(request.page)
        with self._uow.read() as uow:
            return IdentityQueryService(uow).list_registration_requests(request)

    def review_registration(
        self, token: str, request: RegistrationReviewRequest
    ) -> OperationResult:
        principal = self._principal(token, PermissionCode.REQUEST_REVIEW)
        key = request.idempotency_key.strip() if request.idempotency_key else None
        with self._uow.write() as uow:
            store = IdempotencyStore(uow)
            fingerprint = request_fingerprint(
                {
                    "request_id": request.request_id,
                    "approved": request.approved,
                    "role_codes": request.role_codes,
                    "remark": request.remark,
                }
            )
            cached = store.lookup("identity.registration.review", key, fingerprint)
            if cached is not None:
                return cached
            repo = IdentityRepository(uow)
            registration = repo.get_registration_request(request.request_id)
            if registration is None:
                raise NotFoundError("注册申请不存在", {"request_id": request.request_id})
            state_check = identity_rules.can_review_request(registration.status)
            if not state_check.allowed:
                raise BusinessRuleError(state_check.reason)
            if not request.approved:
                repo.review_registration(
                    request.request_id, "rejected", principal.account_id, request.remark or None
                )
                audit_id = self._audit.record(
                    uow,
                    action="identity.registration.reject",
                    actor=principal,
                    target_type="registration_request",
                    target_id=request.request_id,
                )
                result = OperationResult(
                    operation="identity.registration.reject",
                    resource_type="registration_request",
                    resource_id=request.request_id,
                    status="rejected",
                    audit_id=audit_id,
                )
                store.save("identity.registration.review", key, fingerprint, result)
                return result

            username = identity_rules.normalize_username(registration.desired_username)
            if repo.account_exists_username(username):
                raise ConflictError("用户名已被使用")
            if not request.role_codes:
                raise ValidationError("审核通过时必须指定角色")
            roles = []
            for code in request.role_codes:
                role_code = identity_rules.normalize_role_code(code)
                role = repo.get_role_by_code(role_code)
                if role is None or role.status != identity_rules.STATUS_ACTIVE:
                    raise NotFoundError("角色不存在或不可用", {"role_code": role_code})
                roles.append(role)
            person_id = repo.insert_person(
                full_name=registration.applicant_name,
                phone=registration.contact,
                email=registration.email,
                id_number=registration.id_number,
            )
            account_id = repo.insert_account(person_id, username, registration.password_hash)
            for role in roles:
                repo.assign_role(account_id, role.role_id, principal.account_id)
            repo.review_registration(
                request.request_id, "approved", principal.account_id, request.remark or None
            )
            audit_id = self._audit.record(
                uow,
                action="identity.registration.approve",
                actor=principal,
                target_type="registration_request",
                target_id=request.request_id,
                detail={
                    "account_id": account_id,
                    "username": username,
                    "roles": [role.role_code for role in roles],
                },
            )
            result = OperationResult(
                operation="identity.registration.approve",
                resource_type="account",
                resource_id=account_id,
                status="approved",
                audit_id=audit_id,
                data={"request_id": request.request_id, "username": username},
            )
            store.save("identity.registration.review", key, fingerprint, result)
            return result

    def list_role_requests(
        self, token: str, request: RoleRequestQueryRequest
    ) -> PageResult[RoleRequestDTO]:
        principal = self._principal(token, PermissionCode.REQUEST_REVIEW)
        self._page(request.page)
        with self._uow.read() as uow:
            return IdentityQueryService(uow).list_role_requests(request)

    def review_role_request(
        self, token: str, request: RoleRequestReviewRequest
    ) -> OperationResult:
        principal = self._principal(token, PermissionCode.REQUEST_REVIEW)
        key = request.idempotency_key.strip() if request.idempotency_key else None
        with self._uow.write() as uow:
            store = IdempotencyStore(uow)
            fingerprint = request_fingerprint(
                {
                    "request_id": request.request_id,
                    "approved": request.approved,
                    "remark": request.remark,
                }
            )
            cached = store.lookup("identity.role_request.review", key, fingerprint)
            if cached is not None:
                return cached
            repo = IdentityRepository(uow)
            role_request = repo.get_role_request(request.request_id)
            if role_request is None:
                raise NotFoundError("角色申请不存在", {"request_id": request.request_id})
            state_check = identity_rules.can_review_request(role_request.status)
            if not state_check.allowed:
                raise BusinessRuleError(state_check.reason)
            if request.approved:
                if repo.get_account(role_request.account_id) is None:
                    raise NotFoundError("申请账号不存在")
                role = repo.get_role_by_id(role_request.role_id)
                if role is None or role.status != identity_rules.STATUS_ACTIVE:
                    raise NotFoundError("申请角色不存在或不可用")
                repo.assign_role(
                    role_request.account_id, role_request.role_id, principal.account_id
                )
            status = "approved" if request.approved else "rejected"
            repo.review_role_request(
                request.request_id, status, principal.account_id, request.remark or None
            )
            action = "identity.role_request.approve" if request.approved else "identity.role_request.reject"
            audit_id = self._audit.record(
                uow,
                action=action,
                actor=principal,
                target_type="role_request",
                target_id=request.request_id,
                detail={"account_id": role_request.account_id, "role_code": role_request.role_code},
            )
            result = OperationResult(
                operation=action,
                resource_type="role_request",
                resource_id=request.request_id,
                status=status,
                audit_id=audit_id,
            )
            store.save("identity.role_request.review", key, fingerprint, result)
            return result

    # ---------------------------------------------------------------- audit
    def list_audit(self, token: str, request: AuditQueryRequest) -> PageResult[AuditLogDTO]:
        principal = self._principal(token, PermissionCode.AUDIT_READ)
        self._page(request.page)
        with self._uow.read() as uow:
            return IdentityQueryService(uow).list_audit(request)
