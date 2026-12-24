# AI 总结、教室预约与行政班课程分配

> 本文只描述后端 Facade、规则与配置，不涉及前端页面。接口签名总表见 [api-reference.md](api-reference.md)；所有业务方法也可由 HTTP 网关通过 `POST /api/{facade}/{method}` 调用，传输约定见 [http-api.md](http-api.md)。

当前数据库字典为 **schema 3**。三项功能先新增两张独立表（schema 2）；后续修正把教师所属院系改为真实外键（schema 3）：

- `classroom_reservation`：教室预约及审核状态。
- `class_course_assignment`：行政班与教学班课程的分配关系。
- `teacher.college_id → college(college_id)`：第二版修正新增的真实教师学院外键；旧 `department` 自由文本重命名为 `legacy_department` 只作迁移/兼容显示。

`schema.py` 的 `CREATE TABLE IF NOT EXISTS` 会在既有数据库初始化时补建新表；`SchemaManager.initialize()` 把 schema 1/2 原地升级到 3：补建新表、按学院名称/编码回填教师 `college_id`，未匹配的旧文本保留且不强行填入错误学院。旧数据不删改。现有数据库升级前仍建议按交接手册先做冷备。

## 1. AI 学情/教学总结

### 1.1 面向角色与接口

只有学生、教师、辅导员通过各自门面调用，没有管理员 AI 门面。管理员单独持有 admin 角色时不能调用以下接口；若一个账号同时拥有教师等角色，则按其拥有的对应角色资格处理。

| 角色 | Facade / HTTP 方法 | 请求 DTO | 数据范围 |
| --- | --- | --- | --- |
| 学生 | `student.ai_summary` / `POST /api/student/ai_summary` | `StudentAiSummaryRequest(semester_id?, focus?)` | 只读本人档案、本人所选课程、已发布成绩、本人课表 |
| 教师 | `teacher.ai_summary` / `POST /api/teacher/ai_summary` | `TeacherAiSummaryRequest(offering_id, focus?)` | 只读本人主讲或被聘任教学班的名单、成绩统计 |
| 辅导员 | `counselor.ai_summary` / `POST /api/counselor/ai_summary` | `CounselorAiSummaryRequest(class_id, semester_id?, focus?)` | 只读本人当前负责班级的班级报告、预警名单、奖学金候选 |

返回 `AiSummaryDTO`：`audience`、`report_type`、`target_id`、`semester_id`、`title`、`summary`、`model`、`generated_at`、`audit_id`。`focus` 可选，最长 500 个字符。

- 学生/教师的 `semester_id` 不传时使用当前学期；辅导员同理。没有当前学期时返回业务规则错误。
- 教师的教学班必须是本人主讲或被聘任的教学班；辅导员只能访问当前负责的班级；学生只能访问本人数据。
- 传给模型的数据不含手机号、邮箱、身份证号等隐私字段。教师、辅导员上下文中的学生用学号标识。
- 每次成功生成都写 `ai.summary.generate` 审计（只记录受众、目标、学期、模型和字数，不记录提示词全文或总结正文）。

### 1.2 模型服务配置

按 OpenAI Chat Completions（CC）协议调用任意兼容服务商；不绑定具体厂商、不依赖第三方 Python SDK。

| 环境变量 | 默认 / 说明 |
| --- | --- |
| `ACADEMIC_AI_ENABLED` | 默认 `false`；未启用时调用任何 AI 总结接口返回 `SERVICE_UNAVAILABLE`（503），不发起网络请求 |
| `ACADEMIC_AI_BASE_URL` | 默认 `https://api.openai.com/v1`；请求地址为 `{base_url}/chat/completions`（已有该后缀则不重复拼） |
| `ACADEMIC_AI_API_KEY` | 默认空；非空时发送 `Authorization: Bearer <key>`；本地免鉴权兼容服务可不配。`repr` 和 `sanitized()` 不输出此值 |
| `ACADEMIC_AI_MODEL` | 默认 `gpt-4o-mini`；按服务商实际模型名配置 |
| `ACADEMIC_AI_TIMEOUT_SECONDS` | 默认 `30`，必须大于 0 |
| `ACADEMIC_AI_MAX_OUTPUT_TOKENS` | 默认 `800`；`0` 表示请求中不发送 `max_tokens` |
| `ACADEMIC_AI_TEMPERATURE` | 默认 `0.2`，范围 0–2 |

桌面版/独立打包后端也从进程环境读取这些变量：`desktop/backend_runtime.py` 在构造数据库/路径配置后，通过 `AppConfig.from_env()` 把 AI 字段合入同一个 `AppConfig`（v1.1.0 起）。修改环境变量后必须重启后端/桌面进程，刷新页面不会生效。

请求体包含 `model`、`messages`（system + user）、`temperature` 和可选的 `max_tokens`。响应从 `choices[0].message.content` 取文本（兼容 content 为分段文本数组）；HTTP 错误、网络错误、非法 JSON 或空文本统一返回脱敏的 `ServiceUnavailableError`，不把密钥写入错误消息。

实现位置：`academic_backend/infrastructure/ai/openai_compatible.py`、`academic_backend/application/ai/service.py`、`academic_backend/interfaces/dto/ai.py`。外部模型调用发生在数据库读事务关闭之后；成功后再开独立写事务记审计。

## 2. 教室预约（教学优先）

### 2.1 门面接口

学生、教师、辅导员共用同一服务，按 `applicant_role` 区分：

| Python 方法 | HTTP 路由 | 说明 |
| --- | --- | --- |
| `student/teacher/counselor.available_classrooms(token, request)` | `.../available_classrooms` | 查询某日期、节次、周次下可用教室及剩余座位 |
| `student/teacher/counselor.apply_classroom_reservation(token, request)` | `.../apply_classroom_reservation` | 提交预约申请，返回 `OperationResult(status='pending')` |
| `student/teacher/counselor.list_my_classroom_reservations(token, request)` | `.../list_my_classroom_reservations` | 只列本人预约（服务端强制 `requested_by=当前账号`） |
| `student/teacher/counselor.cancel_classroom_reservation(token, request)` | `.../cancel_classroom_reservation` | 取消本人 `pending/approved` 预约 |
| `admin.list_classroom_reservations(token, request)` | `/api/admin/list_classroom_reservations` | 管理员分页筛选全部预约 |
| `admin.review_classroom_reservation(token, request)` | `/api/admin/review_classroom_reservation` | 管理员批准/拒绝 `pending` 预约 |

请求 DTO：

- `ClassroomAvailabilityRequest(semester_id, reservation_date, start_period, end_period, requested_seats=None)`
- `ClassroomReservationApplyRequest(classroom_id, semester_id, reservation_date, start_period, end_period, purpose, requested_seats=None, whole_room=False, idempotency_key=None)`
- `ClassroomReservationCancelRequest(reservation_id, reason=None)`
- `ClassroomReservationReviewRequest(reservation_id, decision='approved'|'rejected', remark=None)`
- `ClassroomReservationQueryRequest(page, reservation_id?, status?, classroom_id?, semester_id?, reservation_date?, requested_by?)`

`available_classrooms` 返回全部在用教室（包括不可用原因）：`ClassroomAvailabilityDTO` 含 `classroom_id`、`building`、`room_number`、`capacity`、`room_type`、`teaching_occupied`、`reserved_seats`、`remaining_seats`、`available`。如果传了 `requested_seats`，只有剩余座位足够的教室才 `available=true`。

### 2.2 规则

- 预约日期必须属于请求学期的 `planned` 或 `active` 状态，并且在学期起止日期内、前 30 周内；星期由 `reservation_date.isoweekday()` 派生，周次按 `(date - semester.start_date).days // 7 + 1` 计算。不能申请今天之前的日期。上课节次范围 1–20，结束后节必须 ≥ 开始节。
- 仅 `active` 教室可申请。普通自习传 `requested_seats`（1 到教室容量）；整间活动传 `whole_room=true`，默认占用整间容量。`whole_room=true` 同时给了不等于容量的 `requested_seats` 会被参数校验拒绝。**整间活动要求在申请时段内没有任何 `pending/approved` 预约且没有教学排课**——即使剩余座位还够，只要已有任何进行中的预约就拒绝（`ConflictError`）。教室容量不设 100 等硬性上限，只用数据录入的 `classroom.capacity` 判断。
- **占用口径**：`pending` 与 `approved` 都占用座位，`rejected`、`cancelled` 不占用。同一教室、同一天、节次/周次区间重叠的预约按座位相加，剩余容量不足即 `ConflictError`。
- **教学任务优先**：同一教室、学期、星期、周次/节次与任何未取消教学班排课重叠时，教室不可预约；`apply` 返回冲突。`available_classrooms` 的 `teaching_occupied=true` 且 `remaining_seats=0`。
- **新排课自动清理**：管理员新增排课时（`admin.create_schedule`），同一事务中自动把冲突的 `pending/approved` 教室预约置为 `cancelled`，写 `cancel_reason`（含教学任务优先说明）及 `classroom.reservation.auto_cancel` 审计。`OperationResult.data.cancelled_reservations` 返回取消数量。教学任务始终优先。
- 管理员只能审核 `pending`：批准前再次检查教学占用与剩余容量；批准或拒绝后 `reviewed_by/reviewed_at/review_remark` 留痕。重复审核、审核非待审状态返回业务规则错误。
- 申请人只能取消自己的 `pending/approved` 预约；已拒绝、已取消不能再取消；重复取消返回 `unchanged`。取消后容量立即释放，但不会覆盖已存在的教学排课。
- 申请支持可选 `idempotency_key`，指纹包含申请人、角色、教室、日期、学期、节次、座位、`whole_room` 和用途；同 key 同内容返回原结果，不同内容触发幂等冲突。
- 所有写操作写审计：`classroom.reservation.apply`、`classroom.reservation.review`、`classroom.reservation.cancel`、`classroom.reservation.auto_cancel`。

实现位置：`application/classroom/service.py`、`infrastructure/repositories/classroom_reservation.py`、`infrastructure/query_services/classroom_reservation_queries.py`、`interfaces/dto/classroom_reservation.py`。

## 3. 行政班课程分配（强制预置）

管理员按**行政班**给一个或多个教学班课程做分配，目标班级当前所有在籍在读学生自动选课；没有按“课程类别”分组的额外数据结构。

| Python 方法 | HTTP 路由 | 请求/返回 |
| --- | --- | --- |
| `admin.assign_class_courses(token, request)` | `/api/admin/assign_class_courses` | `ClassCourseAssignmentRequest(class_id, offering_ids: tuple[int,...])` → `ClassCourseAssignmentResultDTO` |
| `admin.list_class_course_assignments(token, request)` | `/api/admin/list_class_course_assignments` | `ClassCourseAssignmentQueryRequest(page, class_id?, offering_id?, semester_id?)` → `PageResult[ClassCourseAssignmentDTO]` |

`ClassCourseAssignmentResultDTO` 含班级信息、逐教学班的 `items`（`assignment_id`、状态 `assigned`/`existing`、`total_students`、`newly_enrolled_count`、`already_enrolled_count`、`skipped_completed_count`、`skipped_other_count`）和汇总字段 `assigned_course_count`、`existing_assignment_count`、各学生计数及 `audit_id`。

### 3.1 规则

- 权限：管理员或拥有 `offering.manage` 的账号。普通学生/教师门面没有分配入口。
- 教学班 `offering_ids` 必须非空且不重复；教学班必须存在，不能是 `cancelled`/`finished` 状态，所属学期不能是 `archived`。允许 `draft` 状态分配，便于管理员在开放选课前预置；之后仍可按正常流程开放。
- 目标班级必须存在且 `active`。自动选课对象是 `student.current_class_id = class_id AND student.status='active' AND student.study_status='active'` 的当前在籍在读学生；停用、休学等学生不纳入，其他行政班不纳入。
- **容量硬约束**：先按每个教学班现有 `enrolled_count` 预检本次需要新增的选课数；余额不足则整个请求回滚并返回 `ConflictError`。同一请求内的多个教学班保持在一个事务内，要么全部成功要么全部回滚。
- **首次分配时**：对尚无选课记录的学生创建 `enrollment`、`grade` 草稿；对已 `dropped` 的学生重新置为 `enrolled`；对已 `enrolled` 的计为 `already_enrolled_count`；已 `completed` 的跳过；其他状态（如 withdrawn）计入 `skipped_other_count`。每次新增/恢复选课写 `enrollment_status_change`（原因“行政班课程分配自动选课”，`changed_by` 为管理员账号）并递增 `course_offering.enrolled_count`。
- **强制预置语义**：自动选课不检查选课窗口、先修要求或学生个人时间冲突，但仍受教学班容量和有效班级/学籍约束。管理员一次可传多个 `offering_ids`。
- **一次性快照与退课**：`(class_id, offering_id)` 唯一。已经存在分配关系时再次调用不会重复选课（返回 `status='existing'`、新增 0），也不会把学生已主动退掉的课程重新加回来。学生仍通过 `student.drop` 正常退课；如需分配其他教学班课程，管理员重新调用 `assign_class_courses` 并传入新的 `offering_ids`。
- 审计动作：`teaching.class_course.assign`（目标类型 `class_group`，detail 记录分配结果汇总）。`assigned_by`、`assigned_at` 写入分配表。
- 学生自选课 `student.enroll` 增加了**同星期、节次/周次与现状 `enrolled` 课程排课重叠**的检查，冲突返回 `ConflictError` 并附冲突排课。这样同一时间开设的同类替代课程会自然互斥，不需要额外的“同类只能选一门”字段或特判。`student.enroll` 原有容量、先修、窗口、学籍状态与幂等规则不变。

实现位置：`application/class_assignment/service.py`、`infrastructure/repositories/class_assignment.py`、`infrastructure/query_services/class_assignment_queries.py`、`interfaces/dto/class_assignment.py`。

## 4. 本次涉及的核心代码与验证

- 新 DTO：`interfaces/dto/ai.py`、`interfaces/dto/classroom_reservation.py`、`interfaces/dto/class_assignment.py`。
- 新表与版本：`infrastructure/db_adapter/schema.py`（`SCHEMA_VERSION=3`、`classroom_reservation`、`class_course_assignment`、`teacher.college_id` 外键）、`schema_manager.py`（1/2→3 原地升级）。
- 新权限控制复用现有角色自身权限（学生 `student.self`、教师 `teacher.self`、辅导员 `counselor.self`）；管理员审核/分配复用 `classroom.manage`/`offering.manage`。没有新增权限码，因此既有 RBAC 角色映射不需要迁移；除角色权限外，AI 与教室申请人接口还显式检查账号是否拥有对应角色，只有 admin 角色的账号无法冒用学生/教师/辅导员身份。
- 自动测试：`tests/test_ai_client.py`（OpenAI 兼容请求/错误/配置脱敏 5 个）、`tests/integration/test_ai_summary.py`（三角色调用与越权 5 个）、`tests/integration/test_classroom_reservation.py`（座位/整间独占/250 人实际容量/审核/教学优先 5 个）、`tests/integration/test_class_course_assignment.py`（全员自动选课/多教学班/退课/容量回滚/权限/时间冲突 6 个）、`tests/domain/test_teaching_rules.py` 新增教室预约校验与状态机 2 个。教师学院外键另由 `tests/integration/test_organization.py` 和 `tests/integration/test_csv_transfer.py` 覆盖。测试需要隔离 WKGDB 的说明见 [development/backend/testing.md](development/backend/testing.md)。

Schema 2/3 未新增任何权限码或修改既有权限名；`seed_identity_defaults` 会在初始化时照常补充缺失权限/角色关系。
