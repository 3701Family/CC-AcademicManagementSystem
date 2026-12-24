# 模块与实现内容

> 本页回答“哪段代码负责什么”。方法签名的机器可读版本见 [api-reference.md](../../api-reference.md)，层级关系见 [architecture.md](architecture.md)。

## 1. 公开接口：7 个 Facade

总门面是 `academic_backend/app.py` 的 `AcademicBackend`。它把 7 个分门面挂为属性：

| 属性 | facade 文件 | 主要方法（完整列表以代码为准） |
| --- | --- | --- |
| `auth` | `interfaces/facade/auth.py` | `login`、`logout`、`current_user`、`change_password`、`get_permissions`、`submit_registration`、`submit_role_request` |
| `student` | `interfaces/facade/student.py` | `profile`、`available_courses`、`selected_courses`、`enroll`、`drop`、`grades`、`evaluate`、`timetable`、`affiliation`、`ai_summary`、`available_classrooms`、`apply_classroom_reservation`、`list_my_classroom_reservations`、`cancel_classroom_reservation` |
| `teacher` | `interfaces/facade/teacher.py` | `list_offerings`、`roster`、`enter_grades`、`submit_grades`、`request_grade_change`、`timetable`、`grade_statistics`、`ai_summary`、`available_classrooms`、`apply_classroom_reservation`、`list_my_classroom_reservations`、`cancel_classroom_reservation` |
| `counselor` | `interfaces/facade/counselor.py` | `list_classes`、`list_class_students`、`class_grade_statistics`、`warning_students`、`scholarship_candidates`、`class_report`、`ai_summary`、`available_classrooms`、`apply_classroom_reservation`、`list_my_classroom_reservations`、`cancel_classroom_reservation` |
| `reporting` | `interfaces/facade/reporting.py` | `enrollment_report`、`course_saturation`、`teacher_teaching_report`、`teacher_workload`、`room_utilization`、`top_courses`、`export_report` |
| `system` | `interfaces/facade/system.py` | `health`、`recovery_state`、`list_configs`、`set_config`、`get_ai_config`、`set_ai_config`、`test_ai_config`、`list_thresholds`、`set_threshold`、`run_cleanup`、`list_cleanup_batches`、`list_export_tasks`、`trigger_backup`、`list_backups`、`verify_backup`、`restore_backup` |
| `admin` | `interfaces/facade/admin.py` | 84 个方法，组合 5 个原有应用服务 + 报表 + CSV + 教室预约审核 + 行政班课程分配；见下文 2.2–2.6、2.12。 |

Facade 的纪律：

- 只接收/返回 DTO、`OperationResult`、`PageResult` 或标量；不做 SQL、不拼 HTTP、不写业务规则。
- `academic_http` 的 `FacadeRouter` 自动从 Facade 方法签名生成路由和参数目录，不在 HTTP 层单独维护方法白名单。
- 绝大多数方法的首参是 `token`；HTTP 网关会从 `Authorization`/`X-Session-Token` 自动注入。

## 2. application：用例编排

### 2.1 AuthService — `application/auth/service.py`

- `login`：规范化用户名、验证账号状态与口令、创建内存会话、写登录审计；登录失败也留下审计（不记录密码）。
- `logout`：注销当前会话。
- `current_user` / `get_permissions`：返回当前账号、人员、有效角色和权限。
- `change_password`：校验旧口令、写入新哈希，按策略处理现有会话。
- `submit_registration` / `submit_role_request`：注册申请（人员+账号申请）和已有账号的新角色申请，进入待审核队列。
- 账号状态、角色、权限的管理在 `AdminService`/`AdminFacade`，认证服务只负责认证和申请入口。

### 2.2 管理：身份与权限（AdminService）— `application/admin/service.py`

21 个公开方法，覆盖：

- 人员档案：`create_person`、`update_person`、`list_persons`、`get_person`。
- 账号：`create_account`（关联已有 `person_id`、初始口令哈希、可分配初始角色）、`list_accounts`、`get_account_access`、`set_account_status`、`reset_password`。
- 角色权限：`create_role`、`list_roles`、`list_permissions`、`grant_role`、`revoke_role`、`grant_permission`、`revoke_permission`。
- 申请审批：`list_registration_requests`、`review_registration`（批准时建账号并授权，驳回留原因）、`list_role_requests`、`review_role_request`。
- 审计：`list_audit`（分页/筛选查询 `audit_log`）。
- 关键不变量：账号与人员分离且一个人员最多一个账号；系统至少保留一个有效管理员；禁用账号会失效会话；口令只存哈希；审批和授权动作写审计并带幂等保护。

### 2.3 管理：组织与人员（OrganizationAdminService）— `application/admin/organization_service.py`

- 学院 `create_college/list_colleges`；专业 `create_major/list_majors`；班级 `create_class/list_classes/get_class`。
- 学生档案 `create_student/list_students/get_student/get_student_profile`；教师 `create_teacher/list_teachers`；辅导员 `create_counselor/list_counselors`。
- 教师所属院系：`CreateTeacherRequest.college_id` 关联 active 学院并写入真实外键 `teacher.college_id`；旧 `department` 文本仅在按 `college_name`/`college_code` 唯一匹配时兼容解析。`TeacherDTO` 返回 `college_id`、`college_name` 和兼容字段 `department`；`TeacherQueryRequest.college_id` 可筛选，关键词也匹配学院名。schema 2 旧文本迁移保存在 `legacy_department`。
- 学籍状态 `update_student_status`；班级变更 `change_student_class`；班级归属历史 `list_student_memberships`。
- 辅导员负责班级 `assign_counselor`、`list_counselor_assignments`。
- 归属/负责关系通过 start_date/end_date 与唯一约束维护“当前唯一”，变更时关闭旧记录并打开新记录，保留历史。

### 2.4 管理：教学资源（TeachingAdminService）— `application/admin/teaching_service.py`

- 课程与先修：`create_course/list_courses/get_course`、`add_prerequisite/list_prerequisites`。
- 学期：`create_semester/list_semesters/get_semester/get_current_semester`、`update_semester_status`、`set_current_semester`。
  - 一个时间点最多一个 `is_current` 学期；`set_current_semester` 会清除其他当前标记。
  - `create_semester` 同时写入起止、选课窗口、成绩录入窗口；**目前没有更新窗口的用例**（见 [handover-checklist.md](handover-checklist.md)）。
- 教室：`create_classroom/list_classrooms`。
- 开课：`create_offering/list_offerings/get_offering/get_offering_detail`、`update_offering_status`、`assign_offering_teacher/list_offering_teachers`。
- 排课：`create_schedule/list_schedules`、`classroom_timetable`。
- 主要规则：学期状态 `planned→active→closed→archived`；开课状态 `draft→open→closed→finished`，部分可转 `cancelled`；开放前需要有效主讲教师；排课写入前检查教室和教师时间冲突（按周次与节次重叠）；权重和=100；最低开班人数≤容量。
- 教学优先：`create_schedule` 成功写入排课后，在同一事务内自动把同教室、同学期、同星期且周次/节次重叠的 `pending/approved` 教室预约取消（`classroom_reservation.status='cancelled'`）并写 `classroom.reservation.auto_cancel` 审计；`OperationResult.data.cancelled_reservations` 返回数量。

### 2.5 管理：成绩流程（AcademicAdminService）— `application/admin/academic_service.py`

- `lock_grades`：教学班全部在读学生成绩必须已 `submitted`，统一改 `locked`；有未提交的成绩拒绝锁定；幂等并审计。
- `publish_grades`：只有 `locked` 才能发布为 `published`；发布后把对应选课记录批量置为 `completed`，学生可见最终成绩；幂等并审计。
- `review_grade_change`：审核已锁定/已发布成绩的修改申请；通过后写回新成绩并保留修改留痕。
- `list_grade_changes`：分页查询修改申请。

### 2.6 管理：CSV（CsvTransferService + CsvArchiveImportService）

- `list_datasets`：返回 15 个管理员数据集、列和必填项。
- `export_csv`：按 `dataset/content/mode` 导出 CSV；支持空模板表头；带 UTF-8 BOM，便于 Excel 打开。
- `import_csv`：解析、查找自然键和引用、逐行调用现有 admin 用例创建新记录；支持 `skip_existing`（默认）和 `fail_existing`；返回 `created/skipped/error` 等汇总和逐行错误。
- `import_csv_archive`（`application/admin/csv_archive_service.py`）：解包 ZIP、按数据集依赖顺序逐个调用 `import_csv`；支持大小写不敏感/单数文件别名、子目录、逐文件结果和 `data.csv.archive.import` 汇总审计。未知 CSV 文件名/重复数据集/非法路径/加密/大小超限会在导入前整包拒绝；逐行或单文件失败不撤回前面已成功的文件（非全局事务）。
- 支持的数据集：`colleges`、`majors`、`classes`、`persons`、`accounts`、`counselors`、`teachers`、`students`、`courses`、`prerequisites`、`semesters`、`classrooms`、`offerings`、`offering_teachers`、`schedules`。教师 CSV 的学院引用列为 `college_code`（导出同列）；旧 CSV 的 `department` 文本仍可按学院名称/编码唯一匹配作为兼容回退。
- **边界**：CSV 只做管理员基础数据；不导入选课/成绩/评价。导入不更新已有记录；行级失败不回滚之前已成功的行（详见 [csv-import-export.md](../../csv-import-export.md)）。自然键和列说明见 [csv-template-guide.md](../../csv-template-guide.md)。

### 2.7 StudentService — `application/student/service.py`

- `profile` / `affiliation`：本人学籍与当前归属。
- `available_courses`：可选教学班查询。默认取**当前学期**；请求显式传 `semester_id` 时按该学期。列表只包含该学期 `open` 且未满、先修满足的教学班；`enrolled`/`completed` 的 offering 会被 `list_student_offering_ids` 过滤掉，`dropped` 的仍可出现（重新选课）。
- `selected_courses`：本人选课记录和状态。
- `enroll`：
  1. 学生账号必须关联学生档案，且 `student.status` 与 `study_status` 均为 `active`。
  2. 教学班必须 `open`；学期必须 `active`，今天由 `is_selection_open` 在选课窗口内（未配置窗口时退化为学期起止日期）。
  3. 先修满足；容量未满（`increment_offering_enrolled` 条件增量防超卖）；与本人当前 `enrolled` 课程排课在星期/节次/周次上有重叠时返回 `ConflictError`（同类同时段替代课程自然互斥）。
  4. 同一学生—教学班唯一：`enrolled` 已选是幂等 unchanged；`completed` 不允许重复选；`dropped` 可按状态机重新选课。
  5. 新选课创建 `grade(draft)`；写 `enrollment_status_change` 与审计；带幂等键时保存结果。
- `drop`：只允许 `enrolled`→`dropped`，写入原因、状态变更、释放容量、审计和幂等；已退选再次调用是 unchanged。
- `grades`：只返回本人、且已发布的成绩记录（学生端不读草稿/已提交）。
- `evaluate`：`enrolled`/`completed` 可评；教学班评价开放（学期 active/closed 且今天≥学期开始）；分值 1–5；同一学生—教学班唯一评价。
- `timetable`：本人当前/指定学期有排课的课表（周视图由查询服务合并）。

### 2.8 TeacherService — `application/teacher/service.py`

- `list_offerings`：只列本人主讲或聘任的教学班；`roster`：本人教学班学生名单。
- `enter_grades`：只能给本人教学班录入；平时/期末成绩 0–100；总评=平时×权重+期末×权重，保留两位（`ROUND_HALF_UP`）；草稿或已提交可改（提交后仍可改，锁定后不可直接改）；带幂等。
- `submit_grades`：全部在读学生已录入才允许，教师提交后状态 `submitted`。
- `request_grade_change`：对已锁定/已发布成绩发起修改申请（新成绩+原因），幂等；不能直接改锁定/发布成绩。
- `timetable`：本人教学班课表。
- `grade_statistics`：本人教学班成绩统计（平均/最高/最低/及格率/分段等，口径在 reporting 规则/查询中统一）。
- 所有教学班访问都要校验 `teacher_id` 与该 offering 的主讲/聘任关系，不能只凭 offering_id。

### 2.9 CounselorService — `application/counselor/service.py`

- `list_classes`、`list_class_students`、`class_grade_statistics`、`warning_students`、`scholarship_candidates`、`class_report`。
- 数据范围是本人负责（当前有效）的班级；学业预警与奖学金候选使用 `RuleThresholdProvider` 的阈值口径；没有越权访问全校班级的入口。

### 2.10 ReportingService — `application/reporting/service.py`

- 7 个校级报表用例：选课报表 `enrollment_report`、课程饱和度 `course_saturation`、教师授课 `teacher_teaching_report`、教师工作量 `teacher_workload`、教室占用 `room_utilization`、Top N `top_courses`、导出 `export_report`。
- 聚合查询在 `infrastructure/query_services/reporting_queries.py`；`RuleThresholdProvider` 在 `application/reporting/thresholds.py`。统计规则（及格率、分数段、阈值、饱和度、利用率）在 `domain/reporting/rules.py`。
- `export_report` 生成报表 CSV 并记 `export_task`；报表导出是管理员/报表查看权限的功能，学生不通过此入口读他人数据。

### 2.11 SystemService — `application/system/service.py`

- 健康：`health`、`recovery_state`（只读 DB 健康、恢复态、限制与能力）。
- 配置：`list_configs`、`set_config`（value_type 支持 `string/int/decimal/bool`，校验并审计）；阈值：`list_thresholds`、`set_threshold`（非负有限数）。
- AI 服务配置：`get_ai_config`、`set_ai_config`（保存后立即生效；API Key 只写不读，仅返回 `api_key_configured`）、`test_ai_config`（使用已保存配置发一条连接测试并审计）。配置保存在 `ai_service_config(config_id=1)`，覆盖启动环境变量；无记录时回退 `ACADEMIC_AI_*`。
- 运维：`run_cleanup`（干跑/执行、留存期、原因）、`list_cleanup_batches`、`list_export_tasks`、`trigger_backup`、`list_backups`、`verify_backup`、`restore_backup`。
- 备份服务是本地目录冷备，依赖 `ACADEMIC_DATABASE_DATA_DIR`/`ACADEMIC_BACKUP_DIR`；内嵌 WKGDB 需要先 `stop()` 再备份/恢复。离线备份操作要求管理员会话；具体流程见 [operations.md](operations.md) 与 [embedded-wkgdb.md](../../embedded-wkgdb.md)。

### 2.12 AI 总结、教室预约、行政班课程分配

- **`AiSummaryService`**（`application/ai/service.py`）：`summarize_student`/`summarize_teacher`/`summarize_counselor`，只向学生、教师、辅导员门面暴露（无管理员方法）。按角色显式校验 `role_codes` 与对应 `student.self/teacher.self/counselor.self` 权限，收集本人范围数据，关闭读事务后调用 `OpenAICompatibleChatClient`，再开写事务记录 `ai.summary.generate`。上下文不发送手机号/邮箱/身份证等敏感字段。每次调用先由 `application/ai/runtime_config.py::resolve_ai_config` 读取 `ai_service_config`（无记录回退 `ACADEMIC_AI_*`），所以在管理员页面保存后立即生效。详见 [special-features.md](../../special-features.md)。
- **`ClassroomReservationService`**（`application/classroom/service.py`）：可用教室、申请、本人列表、取消、管理员列表/审核；`pending/approved` 占用座位，剩余容量与教学排课冲突在写事务中检查。整间活动（`whole_room=true`）必须在申请时段没有任何 `pending/approved` 预约且无教学排课；座位占用按数据录入的实际 `classroom.capacity` 判断，不设 100 等硬性上限。`cancel_reservations_for_schedule` 由 `TeachingAdminService.create_schedule` 调用，教学任务优先自动取消冲突预约。
- **`ClassCourseAssignmentService`**（`application/class_assignment/service.py`）：管理员按行政班一次分配多个教学班；给当前在籍在读学生自动选课，写 `enrollment`/`grade(draft)`/`enrollment_status_change`，必要时恢复 `dropped`；`(class_id, offering_id)` 唯一，已有分配不再重复选课或撤销学生退课。容量不足整笔请求回滚。强制预置不检查选课窗口/先修/个人时间冲突。

## 3. domain：实体和纯规则

| 目录 | 实体（entities.py） | 主要规则（rules.py） |
| --- | --- | --- |
| `domain/identity` | `Person`、`UserAccount`、`AccountWithPerson`、`Role`、`Permission`、`RegistrationRequest`、`RoleRequest`、`AuditLog` | 用户名/角色码规范化与格式、口令策略、账号可登录、申请审核与禁用账号、角色权限修改限制 |
| `domain/organization` | `College`、`Major`、`ClassGroup`、`Student`、`Counselor`、`Teacher`、`StudentClassMembership`、`CounselorAssignment` | 编码/年份、学籍状态、归属目标、辅导员负责班级唯一性 |
| `domain/teaching` | `Course`、`Prerequisite`、`Semester`、`Classroom`、`CourseOffering`、`OfferingTeacher`、`Schedule`、`ClassroomReservation` | 学分/学时、学期日期、学期/开课状态机、选课窗口、评价开放、权重、排课字段/冲突、教室预约基础校验与审核/取消状态机 |
| `domain/academic` | `Enrollment`、`EnrollmentStatusChange`、`Grade`、`GradeChange`、`CourseEvaluation` | 选课状态机、成绩状态机、加权与绩点、先修、容量、评价分值/可评条件、修改审批 |
| `domain/reporting` | — | 阈值、分数段、成绩汇总、预警等级、奖学金候选、饱和度/利用率、量化口径 |

领域层不访问数据库、不读配置对象、不依赖 FastAPI/HTTP。适合在这里写纯函数单测（`tests/domain/`）。

## 4. infrastructure：技术实现

### 4.1 db_adapter

- `client.py`：`WkgDbClient` 封装 `/api/v2` HTTP，服务账号登录、会话、`health()`、`execute/script`、读事务/写事务、连接重试与超时；`DbHealth`、`DbResult`、`DbColumn` 等数据类。
- `errors.py`：`DbHttpError`、`DbSessionExpiredError` 等协议错误。
- `schema.py`：39 张表、索引、触发器/约束的 SQL 定义（`SCHEMA_VERSION = 4`；新增 `ai_service_config`）。**修改 schema 必须同时写迁移策略和更新 `schema_meta`**，当前初始化流程是版本化建表。
- `schema_manager.py`：`SchemaManager.initialize()` 幂等建表；既有 schema 1/2/3 数据库补表后把 `schema.version` 升级为 4。schema 2→3 的教师学院迁移先重命名旧列 `department→legacy_department`，再用 `ADD COLUMN` + `ADD CONSTRAINT` 两步新增真实外键（WKGDB 不支持 ALTER 内联 REFERENCES）；schema 3→4 只补建 `ai_service_config`。不要用业务代码直接改了运行中数据库而没有初始化逻辑。

### 4.2 repositories

| 文件 | 负责对象（示例方法） |
| --- | --- |
| `identity.py` | person/user_account/role/permission/account_role/role_permission/registration_request/role_request；账号查重、角色指派、审批状态 |
| `organization.py` | college/major/class_group/student/teacher/counselor/membership/assignment；当前班级、当前负责、归属关闭与变更 |
| `teaching.py` | course/prerequisite/semester/classroom/offering/offering_teacher/schedule；当前学期、开课状态、名称快照、排课冲突查询、容量增减 |
| `academic.py` | enrollment/status_change/grade/grade_change/course_evaluation；成绩行、选课行、已通过课程分数、完成选课批量更新 |
| `classroom_reservation.py` | 教室预约写入、按日期/节次的占用座位查询、教学排课冲突查询、审核与取消 |
| `class_assignment.py` | 行政班—教学班分配关系的查询与插入（唯一键幂等） |
| `system.py` | system_config/rule_threshold/cleanup_batch/export_task |
| `audit.py` | audit_log 插入与查询 |

Repository 返回领域 dataclass 或表示行的 dict；不处理 HTTP 或权限。复杂 SQL 留在这一层，不要在 Application 里写 SQL 拼接。

### 4.3 query_services

只读视图/聚合，主要类和职责：

- `IdentityQueryService`：人员、账号、有效角色/权限、申请、审计的分页视图。
- `OrganizationQueryService`：学院/专业/班级/学生/教师/辅导员列表、学生档案和归属。
- `TeachingQueryService`：课程、先修、学期、教室、教学班、排课、聘任列表及详情。
- `AcademicQueryService`：学生选课/成绩列表、教学班名单、成绩修改申请。
- `ReportingQueryService`：成绩统计、预警、奖学金候选、班级报表、选课/饱和度/教师工作量/教室占用/Top N。
- `SystemQueryService`：配置、阈值、清理批次、导出任务。
- `TimetableQueryService`：学生/教师/教室课表和学生归属。
- `CsvTransferQueryService` / `CsvLookups`：CSV 导出与自然键查找。
- `ClassroomReservationQueryService`：按编号/状态/教室/学期/日期/申请人筛选预约分页列表。
- `ClassCourseAssignmentQueryService`：按行政班/教学班/学期筛选课程分配分页列表。

### 4.4 security、audit 与其他

- `security/password.py`：`PasswordHasher`（标准库 `hashlib.scrypt`，独立随机盐，参数随哈希保存；含用户不存在时的 dummy hash 校验以降低时序差异）；明文只出现在 `login` 入参和哈希计算过程中。
- `security/session.py`：`AuthSession`、`AuthSessionStore`（内存 TTL）。进程重启会失效；多实例不共享。
- `security/rbac.py`：权限码枚举、内置角色定义、`seed_identity_defaults`、`Authorizer`（`require` / `has_permission` / `is_admin`）。
- `security/idempotency.py`：`IdempotencyStore`、`request_fingerprint`，持久化到 `idempotency_record`，与业务写在同一事务。
- `audit/service.py`：`AuditService.record` 在 UoW 中插入审计并返回编号；审计查询走 IdentityQueryService。
- `ai/openai_compatible.py`：`OpenAICompatibleChatClient`，POST `{ACADEMIC_AI_BASE_URL}/chat/completions`，Bearer 密钥、超时、响应解析、错误脱敏；`ChatCompletionClient` Protocol 便于测试注入假客户端。
- `export/service.py`：CSV 报表导出辅助。
- `backup/service.py`：`BackupService` 的冷备创建、列表、校验、恢复和操作日志（manifest）。
- `retention/service.py`：`RetentionService.execute` 受控清理（白名单、留存期、原因、批次）。
- `cache/simple.py`：`TTLCache`，仅辅助缓存，不能作为唯一真相。
- `unit_of_work/uow.py`：见 [architecture.md](architecture.md#43-事务与并发边界)。

## 5. interfaces

- `facade/`：7 个门面 + `AdminFacade` 组合。AdminFacade 组合 `AdminService`(身份/审批)、`OrganizationAdminService`、`TeachingAdminService`、`AcademicAdminService`、`ReportingService`、`CsvTransferService`、`CsvArchiveImportService`、`ClassroomReservationService`、`ClassCourseAssignmentService`；学生/教师/辅导员门面共用 `AiSummaryService` 和 `ClassroomReservationService`。
- `dto/`：按域拆分 `academic.py`、`identity.py`、`organization.py`、`teaching.py`、`reporting.py`、`system.py`、`timetable.py`、`data_transfer.py`、`ai.py`、`classroom_reservation.py`、`class_assignment.py`、`common.py`、`serialize.py`。字段名是 HTTP JSON 的公开契约，重命名/删除会破坏调用方和生成文档。
- `errors/`：`ErrorCode`、`AppError` 及 `ValidationError`、`AuthenticationError`、`PermissionDeniedError`、`NotFoundError`、`ConflictError`、`BusinessRuleError`、`IdempotencyConflictError`、`DatabaseError`、`ServiceUnavailableError`、`InternalError`。
- DTO 校验分为 dataclass 字段层（如 `PageRequest` 校验 page≥1）和 business rule 层（domain）；入参类型错误不应靠 HTTP 层单独拦截。

## 6. academic_http：HTTP 网关

| 文件 | 职责 |
| --- | --- |
| `server.py` | `ThreadingHTTPServer` + `BaseHTTPRequestHandler`；路由 `/health`、`/api/routes`、`/api/{facade}/{method}`、`/api/csv/*`；Bearer/`X-Session-Token`；JSON envelope；请求体上限；CSV 上传/下载响应头；loopback CORS。 |
| `router.py` | `FacadeRouter`：从 `AcademicBackend` 的 7 个 facade 自动收集方法、参数名/类型目录，校验并调用；所有方法服务列表契约来自 Facade。 |
| `codec.py` | JSON ↔ DTO：按签名注解构造 dataclass、Enum、date、Decimal、Optional、tuple/list 等。 |
| `errors.py` | HTTP 层错误码映射和 envelope 构造。 |
| `tests/` | codec、router、server 的 35 个测试；使用临时 HTTP 服务/假 Facade，不依赖真实数据库。 |

- 启动：`python -m academic_http --host 127.0.0.1 --port 8080 [--max-body-bytes N]`。
- 业务网关只调用 Facade；特殊 CSV 文件接口是薄封装，最终仍调用 `admin.export_csv/import_csv/import_csv_archive/list_csv_datasets`（见 [http-api.md](../../http-api.md)）。
- CORS 只为 loopback 的 dev Origin 允许跨域请求；不要把它直接当公开互联网服务暴露，除非另行加固认证、限流、TLS、反向代理和源策略。

## 7. academic_wkgdb 与 vendor

- `academic_wkgdb/embedded.py`：`EmbeddedWkgDb`，管理内嵌 WKGDB 子进程启动、健康探测、只停自己启动的进程、`atexit` 清理。入口在 `AcademicBackend.__init__` 和 CLI 中。
- `vendor/wkgdb/`：Windows x64 的 `wkgdb-server.exe`、`wkgdb-cli.exe`、`_internal/`、README 与协议文档，**随仓库提交，不要修改其二进制**。它只通过 HTTP `/api/v2` 被后端使用，后端不直接读写其数据文件。
- 默认配置见 [embedded-wkgdb.md](../../embedded-wkgdb.md)；`runtime/` 数据目录被 `.gitignore` 忽略，不要提交。

## 8. 现有测试与交付范围速查

| 层面 | 覆盖 |
| --- | --- |
| domain | `tests/domain/test_{academic,identity,organization,teaching,reporting}_rules.py`：纯规则与计算 |
| application/integration | `tests/integration/test_{academic,identity,organization,teaching,reporting,system,db_access,schema,embedded_database,csv_transfer,csv_archive}.py`：真实 WKGDB 的用例、权限、状态机、CSV（单表与 ZIP 打包）、嵌入式生命周期 |
| infrastructure | `tests/test_csv_archive.py`、`tests/test_db_adapter.py`、`tests/test_backup.py`、`tests/test_skeleton.py` |
| HTTP | `academic_http/tests/test_{codec,router,server}.py`（路由、编解码含 base64→bytes、CORS、CSV 与 ZIP 文件上传/下载等） |
| 手工主流程 | 见 [testing.md](testing.md)：管理员建账号/开课/排课/开放 → 学生选课 → 教师录成绩/提交 → 管理员锁定/发布 → 学生查成绩 |

对外功能范围以根目录 `README.md` 的“后端概览/文档”和 [api-reference.md](../../api-reference.md) 为准。本手册只介绍后端。
