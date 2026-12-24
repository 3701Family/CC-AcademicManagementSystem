# 后端架构说明

> 对应代码：`academic_backend/`、`academic_http/`、`academic_wkgdb/`。
> 设计背景和原始约束见 [学业管理系统后端架构.txt](../学业管理系统后端架构.txt)；本页以当前实现为准。

## 1. 架构定位

后端是一个**分层清晰的 Python 模块化单体**：

- 单体：同一进程内的 7 个 Facade 共享一次 `AcademicBackend` 装配，不引入消息队列、事件溯源、分布式事务或微服务。
- 模块化：按身份、组织、教学资源、学业过程、报表、系统运维分域；域内再分接口层、应用层、领域层和基础设施层。
- 可嵌入：桌面程序、独立 HTTP 服务或自动化脚本都可以直接创建 `AcademicBackend`；`academic_http` 只是把同一个 Facade 暴露为 HTTP 的传输适配层，不是另一套业务。
- 数据库隔离：业务代码只依赖 `WkgDbClient` 提供的事务会话和执行接口，所有 WKGDB HTTP/JSON 协议细节封装在 `infrastructure/db_adapter/`。

### 不在本手册的后端内部

- `frontend/`：原生 HTML/CSS/ES Modules 页面。它通过 HTTP JSON 或桌面桥接调用 Facade，不承载最终业务规则。
- `desktop/`：`pywebview` 桌面壳、运行时配置、HTTP 网关与内嵌 WKGDB 进程的宿主。它会设置 `ACADEMIC_*` 环境和应用数据目录，但后端业务代码不应反向 import 桌面模块。
- `scripts/build_desktop.py`：打包发布脚本。修改 `academic_backend` / `academic_wkgdb` / `academic_http` 后，要重新构建打包版才会进入 exe；仓库源码运行与打包版运行是两种运行形态。

## 2. 分层与依赖方向

```text
┌──────────────────────────────────────────────┐
│  调用方：桌面壳 / 浏览器前端 / HTTP 客户端     │
└──────────────────────────────────────────────┘
                     │  Python Facade 或 HTTP JSON
                     ▼
┌──────────────────────────────────────────────┐
│  interfaces/facade   Auth/Student/Teacher/...  │  薄门面：只转发参数
│  interfaces/dto      稳定返回结构               │
│  interfaces/errors   AppError + 错误码          │
└──────────────────────────────────────────────┘
                     ▼
┌──────────────────────────────────────────────┐
│  application/*       用例编排                    │
│  ├─ 认证、授权（authenticate + require）          │
│  ├─ 数据范围校验（本人/本人教学班/本人班级）       │
│  ├─ 打开 UoW 事务、幂等、审计                     │
│  └─ 调用 domain 规则和 repository / query service │
└──────────────────────────────────────────────┘
         │                            │
         ▼                            ▼
┌──────────────────────┐     ┌────────────────────┐
│  domain/*             │     │ infrastructure/*    │
│  实体、规则、阈值口径  │     │ repositories        │
│  不依赖 HTTP / DB     │     │ query_services      │
└──────────────────────┘     │ security, audit ... │
                              └────────────────────┘
                                     │
                                     ▼
                           WkgDbClient → WKGDB /api/v2
```

实际 import 方向：

- `domain/*`：frozen dataclass 实体（如 `CourseOffering`、`Student`、`Grade`）和纯规则函数（如 `validate_schedule`、`compute_final_score`、`can_change_offering_status`）。**没有数据库、HTTP 或应用服务依赖。**
- `application/*`：依赖 `domain` 规则、`infrastructure.repositories`、`infrastructure.query_services`、`interfaces.dto`、`interfaces.errors`。用例的权限校验、事务、幂等、审计和跨表编排都在这里。
- `infrastructure/*`：
  - `repositories/*`：写模型和读回实体；SQL 和参数化都在这一层。
  - `query_services/*`：按页面/报表需要的 join、聚合、视图读取，返回 DTO。
  - `db_adapter/*`：WKGDB 协议、连接、错误翻译、schema。
  - `security/*`、`audit/*`、`backup/*`、`retention/*`、`export/*`、`cache/*`、`unit_of_work/*`：横切能力。
- `interfaces/*`：公开 Facade、DTO、错误；Facade 不做业务判断。
- `app.py`：唯一装配点，把 repository/UoW/service/facade/embedded runtime 串起来。

> 边界提醒：当前实现中 application service 会直接引用 `interfaces.dto` 的请求/响应类；保持这一现状，不要在重构时引入循环包依赖。Facade 仍然只做“路由”和类型边界，不要让业务逻辑回流到 Facade。

## 3. 运行期装配：`AcademicBackend`

代码入口：`academic_backend/app.py`。

```text
create_backend(config=None)
  └─ AcademicBackend(config)
       1. AppConfig.from_env(), validate(), configure_logging()
       2. WkgDbClient(config) → UnitOfWorkFactory(db)
       3. AuthSessionStore / PasswordHasher / AuditService / RuleThresholdProvider
       4. 构造应用服务：
            AuthService, AdminService, OrganizationAdminService,
            TeachingAdminService, AcademicAdminService, StudentService,
            TeacherService, ReportingService, CounselorService,
            BackupService, SystemService, CsvTransferService
       5. 构造 7 个 Facade：auth/admin/student/teacher/counselor/reporting/system
       6. EmbeddedWkgDb(config).ensure_started()
       7. 失败时关闭 DB 客户端并抛出；成功后可 initialize_database()
```

要点：

- `AcademicBackend.config` 是冻结的 `AppConfig`；`config.sanitized()` 不包含口令。
- `AcademicBackend` 本身也提供 `health()` 和 `initialize_database()`；业务调用应走 `backend.auth / backend.admin / ...`。
- `initialize_database()` 是**独立于构造函数**的显式步骤：`DatabaseInitializer.initialize()` 运行 `SchemaManager.initialize()`，写入内置角色/权限，再按参数确保首个管理员。
- `close()` 先关闭 DB 会话，再 `stop()` 由本进程启动的内嵌 WKGDB；已存在的外部 WKGDB 不会被关闭。`__enter__/__exit__` 可用于 with 语法。
- 嵌入管理器通过 `backend.embedded_database` 暴露；桌面外壳或冷备恢复代码用得到它。

### 3.1 CLI 入口

`python -m academic_backend <command>`（`academic_backend/__main__.py`）：

| 命令 | 行为 |
| --- | --- |
| `info` | 要求服务账号配置完整；打印 `AppConfig.sanitized()` 的 JSON。 |
| `health` | 允许只填 URL；若配置了自动启动且账号完整，按需拉起内嵌 WKGDB，然后调用 `db.health()`，输出健康、恢复状态、限额与能力。 |
| `init-db` | 要求完整配置；创建表、种子角色/权限、可初始化首位管理员。`--admin-username/--admin-password/--admin-full-name` 或 `ACADEMIC_BOOTSTRAP_ADMIN*` 环境变量。 |

## 4. 读路径与写路径

### 4.1 写路径（以 `student.enroll` 为例）

```text
StudentFacade.enroll(token, EnrollRequest)
  → StudentService.enroll
      1) AuthService.authenticate(token) + Authorizer.require(ENROLLMENT_SELF)
      2) with uow.write() as uow:  # db.locked + begin(read_only=False)
      3) _student(): 账号人员必须关联学生档案
      4) IdempotencyStore.lookup/save(key, fingerprint)
      5) 读取 offering、semester、student、已有 enrollment
      6) domain.teaching.is_selection_open(...) / domain.academic.* 校验
      7) 写 offering.enrolled_count（条件增量）、enrollment、
         enrollment_status_change、grade(草稿)（新选课）、audit_log
      8) OperationResult(status='enrolled', audit_id=...)
      9) __exit__: commit；异常则 rollback
```

这条路径代表所有写用例的骨架：**认证 → 权限 → UoW → 领域校验 → Repository 状态变更 → 审计 → 提交**。

### 4.2 读路径

```text
Facade → Service（认证、权限、page_size 校验）
       → with uow.read() as uow:
            QueryService(uow).xxx() → 返回 DTO tuple/list
       → PageResult / DTO
```

查询服务只读视图/join/聚合，不承担写规则。只返回稳定 DTO，数据库空值、Decimal 与日期由 DTO/序列化层处理。

### 4.3 事务与并发边界

- `UnitOfWork` 绑定**一次 WKGDB 会话事务**：进入时 `db.locked()` 串行化进程内访问并 `begin(read_only=...)`；正常退出 `commit()`，异常退出 `rollback()`（回滚失败会 invalidate 会话并抛内部错误）。
- 写用例必须把同一笔业务的所有写放在同一个 `with uow.write()` 内；Repository 和同一 UoW 内的 QueryService 共用会话。
- `WkgDbClient` 同一时刻只保留一个服务会话，进程内通过锁串行访问；不要绕过 UoW 直接 `db.execute()` 做业务写。
- 逻辑幂等与并发保护：选课用 `IdempotencyStore` 的 key + 请求指纹；容量用 `increment_offering_enrolled` 条件增量；数据库唯一约束作为最后一道兜底（如同一学生同一教学班唯一选课）。
- 事务不跨两个 `AcademicBackend` 进程或两次 Facade 调用。不要跨调用拼“大事务”。

### 4.4 幂等与审计

- 已使用 `IdempotencyStore` 的关键写用例：选课/退课、教师成绩录入/提交/修改申请、管理员成绩锁定/发布/修改审批、注册申请/角色申请审批等，具体可从 `application/` 中的 `IdempotencyStore(` 搜到。
- 约定：幂等键相同但请求指纹不同，会产生幂等冲突而不是静默复用结果；相同 key/指纹返回首次的 `OperationResult`，不重复占用容量或重复写审计。
- `AuditService.record(uow, action=..., actor=..., target_type=..., target_id=..., detail=...)` 在事务内写 `audit_log` 并返回 `audit_id`；`OperationResult.audit_id` 是可回链的审计编号。审计明细不得写入口令。

## 5. 权限模型与数据范围

- 内置角色：`admin`（全部权限）、`student`（本人选课/成绩/评价/查询）、`teacher`（本人授课、名单、成绩录入/修改申请）、`counselor`（负责班级跟踪/报表/预警）。
- 权限码、角色默认权限和 `Authorizer` 在 `infrastructure/security/rbac.py`。`admin` 角色/admin 权限码绕过细粒度权限判断；非管理员必须持有权限码。
- 核心数据范围规则（在 application service 内再加一层，不依赖前端）：
  - 学生：通过账号的 `person_id` 找到 student ID；只能读/改本人选课、成绩、评价。
  - 教师：只能进入 `primary_teacher_id` 或本人聘任记录关联的教学班；改成绩前校验本人授课关系。
  - 辅导员：只能操作/查看本人负责班级范围。
- 公共权限校验入口通常是 `self._principal(token, PermissionCode.XXX)`；该模式同时验证会话并检查权限。
- 会话保存在 `AuthSessionStore` 的内存中（TTL 为配置值，默认 28800 秒）。**重启后端会使已登录会话失效**，但数据库数据保留；不支持多实例共享会话。

## 6. 错误模型与输出

- `interfaces/errors/models.py`：`AppError` 根类；`ErrorCode` 包括 `INVALID_ARGUMENT`、`UNAUTHENTICATED`、`PERMISSION_DENIED`、`NOT_FOUND`、`CONFLICT`、`BUSINESS_RULE`、`IDEMPOTENCY_CONFLICT`、`DATABASE_ERROR`、`SERVICE_UNAVAILABLE`、`INTERNAL_ERROR`。
- Facade 捕获并返回/抛出这些错误；HTTP 层再映射为 `{ok:false, error:{code,message,details}}`（见 [http-api.md](../http-api.md)）。
- 成功写操作统一返回 `OperationResult`（operation、resource_type、resource_id、status、audit_id、message、data）；分页读使用 `PageResult`（items、total、page、page_size），入参使用 `PageRequest`（默认 page_size 20，最大受配置 200 约束）。
- DTO 是 frozen dataclass（`interfaces/dto/serialize.py` 的 `Dto` 基类），列表统一转为 tuple；不直接返回数据库行。
- 错误消息面向用户可读，但不得包含 SQL、堆栈、数据库文件路径或口令。

## 7. 数据访问基础设施

| 组件 | 文件 | 职责 |
| --- | --- | --- |
| `WkgDbClient` | `infrastructure/db_adapter/client.py` | HTTP/JSON 调用 WKGDB `/api/v2`；服务会话登录/保活/失效；超时、连接重试；`health()`；只读/写事务 begin/commit/rollback；查询与脚本执行。 |
| `SchemaManager` | `infrastructure/db_adapter/schema_manager.py` | 读取/执行 `schema.py` 的建表与 schema 版本管理。 |
| `WkgDbClient.locked()` | `client.py` | 进程内会话锁；UoW 和 CLI 用它保证同一时刻只使用一个服务会话。 |
| `UnitOfWork` / `UnitOfWorkFactory` | `infrastructure/unit_of_work/uow.py` | 读/写 UoW 上下文；共享事务会话；`query/query_one/scalar/execute/script` 便捷方法。 |
| Repositories | `infrastructure/repositories/{identity,organization,teaching,academic,system,audit}.py` | 行到领域对象映射、参数化 SQL、插入/更新/查询；领域规则之外的持久化细节都在这里。 |
| QueryServices | `infrastructure/query_services/*` | 面向读模型和统计的查询；返回 DTO。 |
| `DbResult`/`DbHealth` 等 | `db_adapter/client.py` | WKGDB 响应解析到数据类型。 |
| `DatabaseError`/`ServiceUnavailableError` | `interfaces/errors` + `db_adapter/errors.py` | HTTP 层协议错误翻译成后端语义错误。 |

WKGDB 协议、版本与会话细节见 [Communication-Protocol-v2.md](../Communication-Protocol-v2.md)、[embedded-wkgdb.md](../embedded-wkgdb.md)。

## 8. 横切能力

| 能力 | 位置 | 关键实现 |
| --- | --- | --- |
| 配置 | `config/settings.py`、`config/paths.py` | `AppConfig.from_env()` 读取 `ACADEMIC_*`；冻结 dataclass；`validate()`；`sanitized()` 不输出口令。 |
| 日志 | `config/logging.py` | `configure_logging(level)`；口令只保留在内存字段，不写日志。 |
| 密码 | `infrastructure/security/password.py` | `PasswordHasher` 使用标准库 scrypt + 独立随机盐（参数随哈希保存）；`validate_password` 在 domain/identity 规则中，业务代码不保存明文。 |
| 会话 | `infrastructure/security/session.py` | `AuthSessionStore` 内存 TTL 会话；`AuthSession`/`AuthService` 负责登录/登出/当前用户。 |
| RBAC | `infrastructure/security/rbac.py` | `PermissionCode`、`PermissionDefinition`、`RoleDefinition`、`AuthPrincipal`、`Authorizer`；`seed_identity_defaults` 初始化角色与权限。 |
| 幂等 | `infrastructure/security/idempotency.py` | `IdempotencyStore` + `request_fingerprint`；底层 `idempotency_record` 表。 |
| 审计 | `infrastructure/audit/service.py` | 事务内写 `audit_log`，返回审计编号；查询用 `audit_log`。 |
| 导出 | `infrastructure/export/service.py` + `application/reporting/service.py` | 报表 CSV 生成与 `export_task` 记录；具体格式在报表规范中。 |
| 备份恢复 | `infrastructure/backup/service.py` | 冷备创建、manifest、校验、恢复；必须与内嵌 WKGDB 停止/重启配合。 |
| 清理与留存 | `infrastructure/retention/service.py` | 白名单过程数据清理、批次记录、干跑与留存条件。 |
| 缓存 | `infrastructure/cache/simple.py` | `TTLCache`；缓存不是业务真相来源。 |
| 规则阈值 | `application/reporting/thresholds.py` | `RuleThresholdProvider`：从系统配置/阈值表读取，用于预警/奖学金等统计口径；不在代码中散落魔法数。 |

## 9. 内嵌 WKGDB 与 HTTP 网关边界

### 内嵌 WKGDB

`academic_wkgdb/embedded.py` 的 `EmbeddedWkgDb` 只管理进程生命周期：

- `ensure_started()`：`ACADEMIC_AUTO_START_DATABASE=false` 或非本机 `ACADEMIC_DB_URL` 时跳过；已有健康 WKGDB 则附着；否则启动 `vendor/wkgdb/wkgdb-server.exe`，等待健康。
- 只停止**自己启动**的实例；外部实例不动。`stop()` 由 `backend.close()` 调用，`atexit` 兜底。数据目录默认 `runtime/wkgdb-data`。
- 数据、日志、备份路径见 [embedded-wkgdb.md](../embedded-wkgdb.md)；**不要提交 runtime**。

### HTTP 网关

```text
academic_http/server.py   ThreadingHTTPServer + BaseHTTPRequestHandler
  ├─ GET  /health
  ├─ GET  /api/routes
  ├─ POST /api/{facade}/{method}          → FacadeRouter → 对应 Facade 方法
  ├─ GET  /api/csv/datasets
  ├─ GET  /api/csv/export/{dataset}
  └─ POST /api/csv/import/{dataset}?mode=...
```

- `router.FacadeRouter` 维护 facade/method → callable 和参数名/类型目录；`codec` 根据签名自动把 JSON 转 DTO（dataclass/Enum/date/Decimal/嵌套 tuple），`errors` 把 `AppError` 转统一错误响应。
- 认证头：`Authorization: Bearer <token>`，兼容 `X-Session-Token`；`auth.login` 和 `auth.submit_registration` 免令牌。
- 请求体上限默认 1 MB（`--max-body-bytes`）；只允许 loopback 的浏览器 Origin 获得 CORS 允许头（为 WebView/dev 服务），不是开放公网网关。
- 网关不引入第三方 Web 框架；标准库 `ThreadingHTTPServer`。传输规范 [http-api.md](../http-api.md)，CSV 文件接口 [csv-import-export.md](../csv-import-export.md)。

## 10. 如何新增或修改一个用例

以新增“管理员查看某教学班统计”为例：

1. **定 DTO**：在 `interfaces/dto` 对应模块加请求/响应 frozen dataclass（若已有 DTO 可复用）。
2. **定规则**：纯校验/计算放 `domain/<域>/rules.py`；实体字段语义放 entities；不要放数据库查询。
3. **写用例**：加入对应 application service：
   - `principal = self._principal(token, PermissionCode.XXX)`
   - `with self._uow.write()` 或 `read()`
   - 数据范围判断、domain 规则、repository/query service 调用
   - 写操作按需 `AuditService.record`，有重试风险的加幂等
4. **Repository/QueryService**：只在需要时扩展；SQL 参数化，返回 DTO/实体，不向接口层泄露原始行。
5. **Facade**：在 `interfaces/facade/*.py` 加薄方法签名和返回类型。HTTP 会自动发现/路由；无需在 `server.py` 写 if。
6. **测试**：domain 规则单测；application/Facade 集成测试（在 `tests/integration/`，用真实 WKGDB 的隔离库）；涉及 HTTP 的路由/codec 测试在 `academic_http/tests/`。
7. **文档**：更新 [api-reference.md](../api-reference.md)（或重新生成）、本目录 modules/data 相关页和阅读清单。

**不要**：在 HTTP handler 里写业务 if/else；在 domain 里 new DB client；用前端隐藏按钮代替后端授权；用多个 session 绕过 UoW；把密码、会话 token 写审计 detail。
