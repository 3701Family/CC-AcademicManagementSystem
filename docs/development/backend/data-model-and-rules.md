# 数据模型、状态机与业务规则

> 表定义唯一来源：`academic_backend/infrastructure/db_adapter/schema.py`（`SCHEMA_VERSION = 4`）。
> 纯规则唯一来源：`academic_backend/domain/*/rules.py`。本页是交接导读，若不一致以代码为准。

## 1. 39 张表按域分组

| 域 | 表 | 用途 |
| --- | --- | --- |
| 元数据 | `schema_meta` | schema 版本信息 |
| 身份与权限 | `person` | 人员档案，姓名等；可与一个账号关联 |
| | `user_account` | 登录账号，`person_id` 唯一，`username` 唯一 |
| | `sys_role`、`sys_permission` | 角色、权限码定义 |
| | `sys_account_role`、`sys_role_permission` | 账号—角色、角色—权限关联 |
| | `registration_request`、`role_request` | 注册申请、已有账号的角色申请 |
| | `audit_log` | 管理操作审计（actor、action、target、detail 等） |
| 组织 | `college`、`major`、`class_group` | 学院→专业→班级；编码唯一 |
| | `student`、`teacher`、`counselor` | 各角色档案；学生学号/教师工号/辅导员工号唯一，与 `person` 关联；`teacher.college_id → college.college_id` 外键，`legacy_department` 仅保存 schema 2 旧自由文本 |
| | `student_class_membership` | 学生班级归属及历史，`(student_id, class_id, start_date)` 唯一 |
| | `counselor_assignment` | 辅导员负责班级及历史，`(counselor_id, class_id, start_date)` 唯一 |
| 教学资源 | `course`、`prerequisite` | 课程目录；先修关系 `(course_id, prerequisite_course_id)` 唯一，且不能指向自身 |
| | `semester` | 学年学期、起止、选课窗口、成绩录入窗口、状态、`is_current` |
| | `classroom` | 教室；`(building, room_number)` 唯一 |
| | `course_offering` | 学期开课教学班、容量、已选人数、主讲、权重、课程快照 |
| | `offering_teacher` | 教学班聘任教师、教学角色（lecturer/assistant/coordinator）、工作量 |
| | `schedule` | 星期、节次、周次、教室、排课类型 |
| 学业过程 | `enrollment` | 选课记录：学生—教学班唯一，状态、退课时间/原因 |
| | `enrollment_status_change` | 选课状态变更历史（from/to/reason/changed_by） |
| | `grade` | 每选课一行成绩（enrollment 唯一），平时、期末、总评、绩点、状态、录入者 |
| | `grade_change` | 锁定/发布后的成绩修改申请（旧/新分数、原因、审批状态/人/备注） |
| | `course_evaluation` | 学生—教学班唯一的课程评价，三个 1–5 分指标、评语、匿名标记 |
| 系统运维 | `system_config` | 配置键/值/类型 |
| | `rule_threshold` | 规则阈值键/数值 |
| | `export_task` | 报表导出任务 |
| | `cleanup_batch` | 清理批次（目标表、条件、扫描/删除数、dry-run、原因、执行者） |
| | `backup_record` | 冷备记录（路径、状态、checksum、文件数、备注、恢复时间） |
| | `idempotency_record` | 幂等键、操作、请求哈希、首次结果 JSON |
| AI 服务 | `ai_service_config` | 单行配置（`config_id=1`）：启用开关、Base URL、API Key、模型、超时、最大输出 Token、温度、更新人/时间；读取优先级高于启动环境变量 |
| 教室预约 | `classroom_reservation` | 教室、学期、日期/周次/节次、申请座位、是否整间、用途、状态、申请人/角色、审核人/备注、取消原因；`pending/approved` 占用容量 |
| 行政班分配 | `class_course_assignment` | 行政班—教学班的一次性课程分配关系，`(class_id, offering_id)` 唯一；记录分配人和时间 |

计数为 39（含 `schema_meta`）；没有任何业务硬删除入口；清理服务只接受 `config/dictionaries.py` 的 `CLEANUP_WHITELIST`。

## 2. 必须知道的关系与约束

- **人员—账号—角色**：`person` 1:0..1 `user_account`（`person_id UNIQUE`）；账号可有多条有效角色（`sys_account_role`），角色有多个权限。账号与人员分离，教师/学生/辅导员档案各自通过 `person_id UNIQUE` 关联人员。
- **组织归属**：`college → major → class_group`；学生有 `major_id`、`current_class_id`；归属历史写 `student_class_membership`，旧记录关闭后新记录生效，当前归属查询以此为准。辅导员负责班级同理。
- **教师所属院系**：`teacher.college_id` 可为空并引用 `college(college_id)`，数据库层是真正的 FOREIGN KEY（非法值报 `23503`）。`TeacherDTO` 返回 `college_id`、`college_name` 和兼容字段 `department`（有学院时等于 `college_name`，否则回退旧 `legacy_department`）；教师列表支持 `college_id` 筛选，关键词也匹配学院名。新写入只使用 `college_id`；旧 `department` 文本仅在能按学院名称/编码唯一匹配时解析为 `college_id`，否则报校验错误，不再写自由文本。
- **开课快照**：`course_offering` 含 `course_code_snapshot`、`course_name_snapshot`、`credits_snapshot`、`course_type_snapshot`。后续修改课程名称/学分**不应改变已开教学班历史显示**；报表与选课页应读快照字段。
- **教学班唯一键**：`UNIQUE(semester_id, course_id, section_no)`；同一学期同一课程可以多个教学班，但同 section 不可重复。一个教学班对同一教师只能聘任一次 (`UNIQUE(offering_id, teacher_id)`)；`primary_teacher_id` 为主讲。
- **排课唯一键**：`UNIQUE(offering_id, weekday, start_period, start_week)`；星期 1–7（周一到周日）、节次 1–20、周次 1–30；`end_period >= start_period`、`end_week >= start_week`。**唯一键只防同一开课重复起始时段，跨开课的教室/教师冲突由应用层规则检查**。
- **选课唯一性**：`UNIQUE(student_id, offering_id)`；`grade.enrollment_id UNIQUE`；`grade(student_id, offering_id) UNIQUE`；`course_evaluation(student_id, offering_id) UNIQUE`。因此选课记录会保留，退课是状态变更而不是删除。
- **容量不变量**：`course_offering.enrolled_count` 有 `0 ≤ count ≤ capacity` 的 CHECK；选课用条件自增，退课自减；选课事务同时创建选课记录和草稿成绩。
- **通用状态 CHECK**：数据库层对枚举（状态、星期、分数范围等）有 CHECK；应用层规则再给出用户可读错误；两层都不能绕过。
- **审计与幂等**：审计和 `idempotency_record` 与业务写在同一 UoW；同名幂等键复用但请求不同会返回 `IDEMPOTENCY_CONFLICT`。
- **AI 服务配置**：`ai_service_config` 只有 `config_id=1` 一行，`api_key` 可为空；所有 AI 总结请求由 `resolve_ai_config` 先读此表，有记录则覆盖启动时 `ACADEMIC_AI_*` 环境配置，无记录时才回退环境/default。密钥只写不读：`AiServiceConfigDTO` 仅返回 `api_key_configured`，不返回密钥。`system.set_ai_config` 保存后立即生效；`system.test_ai_config` 使用已保存配置发送无业务数据的连接测试并写审计。
- **教室预约约束**：节次/周次 1–20 / 1–30，`end_period ≥ start_period`，`requested_seats > 0`，`whole_room` 默认 false，状态限定 `pending/approved/rejected/cancelled`，申请人角色限定 `student/teacher/counselor`。容量上限（教室 `capacity`）和教学占用是跨表规则，由 application 在写事务中检查。
- **行政班分配约束**：`UNIQUE(class_id, offering_id)` 防止同一行政班对同一教学班重复分配；学生自动选课仍写入原有 `enrollment`/`grade`/`enrollment_status_change`，课程容量不变量仍由 `course_offering.enrolled_count` 的 CHECK 与条件增量守住。

## 3. 状态机

### 3.1 学期 `semester.status`

```text
planned ──→ active ──→ closed ──→ archived
   │          (self)      (self)      (self)
   └──── self
```

- 合法转换来自 `domain/teaching/rules.py`：`planned→{planned,active}`、`active→{active,closed}`、`closed→{closed,archived}`、`archived→{archived}`。
- `is_current` 是另一独立标志：`set_current_semester` 清除其他当前标记，最多一个当前学期；并不是所有 active 学期都是当前。
- **默认学生端选课数据看当前学期 `is_current`（`available_courses` 不传 semester_id 时取当前学期）。** 非当前学期的开放教学班不会出现在学生端默认列表。

### 3.2 教学班 `course_offering.status`

```text
draft ──→ open ──→ closed ──→ finished
  │        │          │
  └────────┴──→ cancelled
```

- 合法转换：`draft→{draft,open,cancelled}`、`open→{open,closed,cancelled}`、`closed→{closed,finished}`、`finished→{finished}`、`cancelled→{cancelled}`。
- 新建开课默认 `draft`；必须设置有效主讲教师才能成为有效可开放教学班；`open` 是学生可选的前置条件之一。
- 可以跳过 draft→closed 等转换吗？不行，要按状态机和服务校验走。

### 3.3 选课 `enrollment.status`

```text
enrolled ──→ dropped ──→ enrolled   （重新选课）
    │  ├──────→ withdrawn（不允许再改）
    │  └──────→ completed（成绩发布后）
```

- 合法转换：`enrolled→{enrolled,dropped,withdrawn,completed}`；`dropped→{dropped,enrolled}`；`withdrawn→{withdrawn}`；`completed→{completed}`。
- 学生 `drop` 只接受 `enrolled`；重复退选返回 unchanged；退课重新选课会更新原记录和写 `enrollment_status_change` 历史。
- 成绩发布时后端批量将本教学班有效选课置为 `completed`（`complete_enrollments_for_offering`），所以已出分后显示“已完成”。

### 3.4 成绩 `grade.status`

```text
draft ──→ submitted ──→ locked ──→ published
  ↑           │
  └──（规则允许 submitted→draft；教师保存/录入与 submit_grades 是分开的动作）
```

- 代码允许转换：`draft→{draft,submitted}`、`submitted→{submitted,draft,locked}`、`locked→{locked,published}`、`published→{published}`。
- 教师可直接修改 `draft`/`submitted` 的平时、期末成绩；`locked`/`published` 不允许直接改，必须走 `grade_change` 申请。
- 教师 `submit_grades` 要求全部在读学生已录入（无缺失），全部置 `submitted`；管理员 `lock_grades` 要求全部已提交；`publish_grades` 要求全部已锁定，并同时完成选课记录。
- `grade_change.request_status`：`pending→approved | rejected`；只有 `pending` 可审。

### 3.5 其他状态

| 对象 | 取值 / 转换 | 备注 |
| --- | --- | --- |
| 账号 `user_account.status` | `active / disabled` | 禁用会注销会话；至少保留一个有效管理员 |
| 人员/学院/专业/班级/教师/学生/课程/教室 | `active / inactive`（有的用 status 字段） | 核心档案只停用，不硬删 |
| 学生学籍 `student.study_status` | `active / suspended / leave / graduated / withdrawn` | 选课要求 `student.status == active` 且 `study_status == active` |
| 申请 `registration_request.status`、`role_request.status` | `pending / approved / rejected` | 只有 pending 可审；审核写审计 |
| 导出任务 `export_task.status` | `pending / running / completed / failed / cancelled` | 清理只允许终态 |
| 清理批次 `cleanup_batch.status` | `completed / failed` | 清理目标有白名单 |
| 备份 `backup_record.status` | `available / restored / failed` | 冷备需停内嵌 WKGDB |
| 教室预约 `classroom_reservation.status` | `pending→approved/rejected`；`pending/approved→cancelled` | 只有待审可审；`rejected/cancelled` 无后续转换；新增排课冲突时系统可把 `pending/approved` 自动置为 `cancelled` |

## 4. 选课可见性与成功条件（最容易踩坑）

**“某门课不可见/不可选”不是单一原因**，依次检查：

1. **教学班所属学期**：`student.available_courses` 默认只查当前学期；旧学期（非当前）即使开放，默认不显示。若直接传 `semester_id=旧学期id`，后端可以列出该学期的开放教学班，但选课时仍会校验该学期的选课窗口。
2. **教学班状态**：只有 `open` 才会由 `list_open_offering_rows` 返回；`draft/closed/finished/cancelled` 不行。
3. **学期状态与选课窗口**：`enroll` 要求 `semester.status == active`；若 `selection_start/end` 都存在，今天必须在窗口内；否则退而使用 `semester.start_date/end_date`。窗口过期时会被“当前不在选课时间窗口内”拒绝。
4. **学籍**：学生档案 `status` 与 `study_status` 都必须是 `active`。
5. **先修**：需要先修课程已通过且 `final_score ≥ prerequisite.min_score`（默认 60）。
6. **容量**：`enrolled_count < capacity`；满了会被拒绝。
7. **已选/已完成**：同一学生—教学班已有 `enrolled` 是幂等 unchanged；`completed` 不能再选；`dropped` 可以重新选。
8. **时间冲突**：`student.enroll` 还检查新教学班每一条排课与本人当前 `enrolled` 课程排课是否同星期、节次区间重叠且周次重叠；有则 `ConflictError`。`completed` 和 `dropped` 的选课不参与冲突；管理员行政班强制分配不检查此项。
9. **成绩门槛**：先修判断看已发布、已通过的成绩（查询 `list_passed_course_scores`）。

> `available_courses` 的列表筛选并没有调用 `is_selection_open`；所以可能会看到“列表有但提交被拒”的窗口外情况。默认查询取当前学期，通常会掩盖这一点；排障时不要只看列表。

### 排课冲突

`create_schedule` 写入前检查：

- 同一**教室**在同一星期、节次区间、周次区间重叠 → 冲突；
- 同一**教师**（主讲/聘任）在同一时间重叠 → 冲突；
- 节次新区间与已有区间重叠的判定是 `startA ≤ endB and startB ≤ endA`，周次同理；
- 学期隔离由开课所属 semester 决定（不同学期不比较）。
- 新增排课成功后，同一事务自动取消该教室、该学期、同一星期/周次/节次重叠的 `pending/approved` 教室预约（教学任务优先），并写审计；新排课不检查/不避让已有预约。

### 教室预约补充规则

- 普通按座位申请占用 `requested_seats`（必须 1 ≤ seats ≤ 教室 `capacity`）；`pending/approved` 的预约都计入已占座位，`rejected/cancelled` 释放。
- **整间活动独占**：`whole_room=true` 时，除了不能与教学排课冲突，还要求该时段没有任何 `pending/approved` 教室预约（哪怕剩余座位还够也不允许）；被占用时返回 `ConflictError`。整间申请的 `requested_seats` 取教室实际 `capacity`。
- **容量无硬性上限**：教室容量只要求大于 0，不设 100 或其他上限；整间活动的占用座位数直接取数据录入的 `classroom.capacity`，预约规则也完全按这个实际容量判断。

## 5. 成绩、绩点、预警口径

### 5.1 加权和绩点

- `total = usual_score × usual_weight% + exam_score × exam_weight%`，`ROUND_HALF_UP` 保留 2 位小数（`quantize_score`）。
- 默认权重：平时 40%、期末 60%；创建开课可配置，但必须和为 100。
- 输入分数范围：0–100；平时和期末均可为空，教师录入后算总评和绩点。
- 绩点表（`domain/academic/rules.py::compute_grade_point`）：

| 总评 | 绩点 | | 总评 | 绩点 |
| --- | ---: | --- | --- | ---: |
| ≥90 | 4.00 | | ≥75 | 2.70 |
| ≥85 | 3.70 | | ≥72 | 2.30 |
| ≥82 | 3.30 | | ≥68 | 2.00 |
| ≥78 | 3.00 | | ≥64 | 1.50 |
| ≥60 | 1.00 | | <60 | 0.00 |

- 及格线默认 60；默认规则阈值见下。学生平均成绩、及格率等由已发布成绩统计（报表查询里计算）。

### 5.2 规则阈值

`config/dictionaries.py::DEFAULT_RULE_THRESHOLDS` 是默认值，`system.thresholds` 表可覆盖，`RuleThresholdProvider` 缓存 30 秒并提供 `invalidate()`。当前默认：

| rule_key | 默认 | 用途（按名称/代码使用） |
| --- | ---: | --- |
| `pass_score` | 60 | 及格线 |
| `good_score` | 80 | 良好线 |
| `excellent_score` | 90 | 优秀线 |
| `warning_average_score` | 60 | 学业预警平均分阈值 |
| `warning_failed_courses` | 2 | 预警不及格门数阈值 |
| `scholarship_min_average` | 85 | 奖学金候选最低平均分 |

- 预警/奖学金候选在 `domain/reporting/rules.py` 与 `infrastructure/query_services/reporting_queries.py` 中实现；改阈值口径时别只改 SQL。
- 修改阈值后，`RuleThresholdProvider` 的缓存需要失效；通过 service 改阈值时会调用失效逻辑（见 `SystemService.set_threshold`）。
- `system_config` 的种子默认：`academic.allow_self_registration=true`、`academic.max_page_size=200`、`retention.default_days=365`（`config/dictionaries.py`）。

### 5.3 选课状态影响

- 成绩发布后 `enrollment.status` 变 `completed`；学生可以查看已发布成绩；退课不再允许（只有 enrolled 可退）。
- `course_evaluation` 允许 `enrolled` 或 `completed`；评价开放要求学期 `active` 或 `closed` 且当前日期 ≥ 学期开始；评价分数 1–5。
- `grade_change` 只针对已有总评的 locked/published 成绩，原因必填；审批通过会写回成绩并保留旧值。

## 6. 系统配置与清理白名单

- 清理目标白名单（`CLEANUP_TARGETS` / `CLEANUP_WHITELIST`）：
  - `idempotency_record`
  - `export_task`（只允许 `completed/failed/cancelled`）
  - `registration_request`（允许 `pending`/`rejected`；具体按留存与条件）
  - `role_request`（同上）
- 其他表不是清理目标。`RetentionService.execute` 要求明确的 `target_table`、条件/留存期（以请求 DTO 为准）、`dry_run` 与原因，并写 `cleanup_batch` 与审计。
- 备份/恢复、导出目录、数据目录都是运行时路径，不存数据库内；变更目录配置见 [operations.md](operations.md)。

## 7. 数据模型维护规则

1. 改表结构：先改 `schema.py`，同时更新 `schema_meta` 的版本策略/迁移说明；不要只改运行库。当前没有通用自动增量迁移框架；现有受控升级是 `initialize()` 中内置到 schema 4 的路径：schema 1→2 仅补建 `class_course_assignment`、`classroom_reservation` 两张独立表（`CREATE TABLE IF NOT EXISTS`）；schema 2→3 把 `teacher.department` 重命名为 `legacy_department`，新增普通列 `college_id` 后用独立 `ADD CONSTRAINT fk_teacher_college FOREIGN KEY ...` 建真实外键，按学院名称/编码回填，再创建教师学院索引，最后更新 `schema.version`。WKGDB 的 `ALTER TABLE ADD COLUMN` 不支持内联 `REFERENCES`，所以必须分两步。schema 3→4 只新增 `ai_service_config` 表，由 `CREATE TABLE IF NOT EXISTS` 幂等补建。升级已有数据库前仍先备份并核对新 SQL；以后若改旧表字段，需要单独迁移路径，不能照搬“只建新表”的做法。
2. 新表若需要清理：只能明确加入白名单与状态过滤，并在 `RetentionService` 中有测试；默认不删核心数据。
3. 新字段/枚举：同步 domain entities、DTO、repository 映射、schema CHECK、测试与 [api-reference.md](../../api-reference.md)。
4. 禁止在应用代码里硬编码表名/列名拼 SQL：统一走 repository/query service 的参数化查询。
