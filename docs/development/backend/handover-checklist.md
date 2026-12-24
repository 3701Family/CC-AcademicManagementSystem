# 后端交接检查清单、限制与后续建议

> 这份清单是“接手第一天不要踩的坑”和“当前实现边界”。
> 验证命令与手工验收步骤见 [testing.md](testing.md)，运行参数见 [operations.md](operations.md)。

## 1. 交接当天先核对

- [ ] Python 3.10+；Windows x64 才有内嵌 WKGDB 发布包；确认 `vendor/wkgdb/wkgdb-server.exe` 存在且未被修改。
- [ ] `$env:PYTHONPATH = (Get-Location).Path` 后再运行 `python -m academic_backend info`、领域单测、HTTP 测试。
- [ ] 准备**独立测试数据库**后再启用 `ACADEMIC_RUN_INTEGRATION=1`；不要直接用演示数据目录跑集成测试。
- [ ] 阅读 [architecture.md](architecture.md) 的分层和 [data-model-and-rules.md](data-model-and-rules.md) 的状态机。
- [ ] 认识 WKGDB 服务账号与系统管理员账号的区别；不要把任何真实口令写进仓库/测试/聊天记录。
- [ ] 确认当前运行形态：是进程内 `create_backend()` 还是独立 `python -m academic_http`；两者共用同一套后端实现，但部署方式、端口和配置来源要确认。
- [ ] 确认一个可回滚的冷备或可丢弃测试数据目录，再进行数据/结构变更。

## 2. 高优先级坑位

### 2.1 学期与选课（最容易误判）

1. **`is_current` 和 `status=active` 是两个独立条件。**
   - `set_current_semester` 只拒绝 `archived` 学期；`planned`/`closed` 学期理论上也能被设为 current。
   - 但学生 `enroll` 要求 offering 所属学期的 `status == active` 且在选课窗口；虽然 `available_courses` 默认按 is_current 学期取数，但选课时还会验证窗口。
   - 排障时两项都要查，不能只看顶栏的“当前学期”。
2. **学生端默认只查当前学期。** 非当前学期即使教学班是 `open`，默认列表也不显示。`available_courses(token, semester_id=...)` 显式传学期可列旧学期开放班，但 `enroll` 仍按那个学期校验，窗口过期会被拒。
3. **选课窗口在创建学期时写入，当前没有更新窗口的公开用例。** `create_semester` 接收 `selection_start/end`，但 Facade 只有 `update_semester_status`、`set_current_semester` 等，没有改日期的方法。要让一个有旧窗口的学期重新开放选课，不是把 `is_current` 切过去就行；需要新建学期或补一个后端 update 用例（并配测试/审计/权限）。
4. **学期编码唯一，但 `academic_year + term` 在 DB 没有唯一约束。** 同一学年同一 term 可能重复建出多个 code（如 `20262`、`20263`），它们可以同时存在；只有一个是 current。建学期前先 `list_semesters` 查重，避免学生选到旧学期。`set_current_semester` 静默清除其他 current 标记，改之前确认顶栏和 `is_current`。
5. **选课列表筛选与提交校验不完全一样。** `available_courses` 不调用 `is_selection_open`；它会先列出 open、未满、先修满足的班，并过滤掉该学生 `enrolled`/`completed` 的 offering（`dropped` 仍可出现，可重新选课）。因此窗口外可能出现“列表能看到，点选被拒”。读业务错误比只看列表可靠。
6. **`selection_start/end` 可空。** `is_selection_open` 在都没有时退化为 `start_date≤today≤end_date`；只填一个会被 `validate_semester_dates` 拒绝。没有“暂停选课”专用字段，只能改状态/窗口（当前无改窗口 API）。
7. **排课不是开放教学班的强制前置。** `update_offering_status→open` 只校验有效 active 主讲教师；没有排课也能开放。开放前应人工确认有排课；否则学生能选但课表为空。
8. **排课没有公开的 update/delete 用例**（只有 create/list/classroom_timetable）；不冲突检查也只覆盖同一学期内的教室与教师。开课详情/容量/权重/学期归属等没有一般 update API（只有状态、主讲教师聘任等已有方法）。改这些不是“点一下编辑”，通常要新增用例或做受控 SQL/迁移。
9. **`withdrawn` 选课状态在规则中定义了转换，但当前公开 Facade 没有单独的 withdraw 用例**；实际学生流程是 `enroll`、`drop`（可重复选课）。不要按架构图假设有退学/作废课程专用接口。
10. **发布成绩会自动把选课状态置 `completed`**；之后不能退课/重复选。成绩发布不可撤回（规则只允许 published→published），改分只能通过锁定/发布后的修改申请。

### 2.2 成绩与审批

- 成绩权重在开课时写入（默认 40/60），权重和必须 100；改权重不是公开用例。
- 教师只能在本人教学班录入；成绩 `locked`/`published` 直接录入会被拒，只能 `request_grade_change` 后管理员 `review_grade_change`。
- `lock_grades` 要求该教学班所有在读学生成绩均为 `submitted` 且至少有一个在读学生；`publish_grades` 要求全部已 `locked`。没有在读学生不能锁。
- 发布时 `grade.status` 变为 `published`，`enrollment.status` 变为 `completed`；学生成绩查询只返回已发布成绩。不要为了“方便改分”绕开状态机直接 UPDATE `grade`。
- 修改申请的 `old_score`/`new_score` 要留痕，原因必填；审批通过后重新计算和写回。
- 修改阈值后注意 `RuleThresholdProvider` 的 30 秒缓存；`SystemService.set_threshold` 已调用失效。绕过服务写表不会自动失效。

### 2.3 账号、权限与审计

- **教师档案 ≠ 教师账号**：只创建 `teacher` 档案或 `person` 不会产生登录账号；`create_account` 必须关联已有 `person_id` 并授予 `teacher` 角色（或走注册/角色申请审批）。登录后教师服务还要通过 `person_id` 找到教师档案并确认是本人教学班。
- **教师所属院系必须是学院外键**：新调用方传 `CreateTeacherRequest.college_id`，DTO 读 `college_id`/`college_name`（`department` 只是兼容显示别名）。旧 `department` 自由文本若仍传入，只有能唯一匹配 `college_name`/`college_code` 才接受，不会写入关系字段；迁移后的旧文本保存在 `legacy_department`，未匹配的 `college_id` 为空。教师 CSV 使用 `college_code`，旧 `department` 列仅兼容回退。
- 一个人员最多一个账号；一个账号可多角色；但 `teacher/person`、`student/person` 档案需正确关联，否则用例会报“未关联教师/学生档案”。
- 禁用账号会使其会话失效；系统至少保留一个有效管理员。`init-db` 不会重置已有管理员口令。
- 会话存在进程内存，重启全部失效；多进程/多实例不共享会话。不要开多个 HTTP 网关进程却期待共享登录态。
- 权限和业务范围由后端校验；不要在调用方隐藏入口就认为已授权。管理员有 `admin` 角色和权限绕过多数细粒度权限，但 AI 总结与教室申请人接口还显式要求账号拥有对应 `student/teacher/counselor` 角色，纯管理员账号不能冒用；管理员审核/行政班分配走各自 admin 权限。
- 审计和 `OperationResult.audit_id` 是核对入口；失败/被拒操作不一定有业务审计编号，但登录失败等认证事件会写 `auth.login` 失败审计。不要通过猜测审计编号判断操作成功，读 toast/return 结果。
- `audit_log.detail`、日志、错误 details 不写密码、会话 token、完整个人敏感字段。

### 2.4 数据库、备份与事务

- 数据库访问只有 `WkgDbClient` 的 HTTP/JSON v2 路径；不要直接读写 WKGDB 数据文件，不要在业务 service 里绕过 UoW 再开 session。
- `UnitOfWork` 绑一个会话事务；异常回滚失败会使会话失效并抛内部错误。测试/运维不要试图跨两次 Facade 调用拼事务。
- `WkgDbClient` 单会话 + 进程内锁是**单进程**设计；多进程访问同一 WKGDB 的并发/会话行为不是这套网关的设计目标。
- 内嵌 WKGDB 只停自己启动的实例；外部实例不受 `embedded_database.stop()` 控制。`init-db`/`health` CLI 结束时会停掉自启实例。
- 冷备/恢复必须停 WKGDB；`BackupService` 是**本地数据目录冷备**，不是热备、不是 PITR、不自动备份远端 DB。恢复必须 `confirm=True` 且先通过校验。
- 清理仅白名单过程表（`idempotency_record`、`export_task`、`registration_request`、`role_request`），有留存期/状态过滤/`dry_run`/原因/批次审计；核心成绩/选课/审计等不在其中。
- 数据库当前是 `schema_version=4`（39 张表）。1→2 新增两张独立表；2→3 增加 `teacher.college_id` 外键、`legacy_department` 迁移旧文本并回填，由 `initialize()` 在同一事务内完成（WKGDB 的 ALTER 加列不能内联 REFERENCES，要先 `ADD COLUMN` 再 `ADD CONSTRAINT`）；3→4 只新增 `ai_service_config` 表。没有通用自动增量迁移框架，后续若改旧表字段仍要备份、写迁移路径、更新 schema_meta 和测试，不能用“删库重新初始化”当作生产迁移。

### 2.5 CSV 与 HTTP

- CSV 只有 15 个管理员数据集，不含选课/成绩/评价；导入只创建不更新。自然键重复 `skip_existing`（默认）或 `fail_existing`。
- **CSV 导入不是整体原子事务**：单行失败不会回滚之前成功行；最多返回前 1000 条错误（`errors_truncated`）。先备份、按依赖顺序、看汇总/逐行错误。
- ZIP 压缩包批量导入自动按依赖顺序解析。未知 CSV 文件名/重复数据集/非法路径/加密/大小超限会**在导入前整包拒绝**；文件级失败（缺列、空文件、非 UTF-8）不阻止后续文件继续，只会出现在 `files[].status="failed"`，此时 HTTP 仍是 200，调用方必须检查 `failed_files` 与逐文件结果。上限：256 条目、单文件 16 MiB、总解压 64 MiB。
- 压缩包导入和单表一样不是全局事务：某文件失败不会回滚之前已导入文件；每个文件分别写 `data.csv.import` 审计，根结果另写 `data.csv.archive.import` 汇总审计。文件可用规范复数名或常见单数别名（不区分大小写），仅读取 ZIP 内的 `.csv`。
- CSV 的账号密码会出现在 CSV 文本中；导入完清理临时文件，不提交/上传公开仓库。
- HTTP 网关只绑定 loopback 是推荐姿势；无 TLS、无限流、无公网反向代理配置；CORS 仅放行 loopback Origin。对外部署是另一层安全工程，不是本项目已覆盖的能力。
- HTTP 请求体默认 1 MB，可通过 `--max-body-bytes` 调；网关没有数据库连接池/异步框架，双进程并发网关并非测试目标。
- HTTP 路由是 Facade 自动发现；不要在 `server.py` 写业务分支。增加 Facade 方法后 HTTP 自动可用，但调用方 DTO 字段/权限文档要同步。

### 2.6 运行环境与数据目录

- 源码运行的默认 WKGDB 数据在仓库 `runtime/wkgdb-data`（gitignored），由 `ACADEMIC_DATABASE_DATA_DIR` 控制；连接/清理前先确认实际路径。
- `runtime/`、日志、导出、备份都不要提交；`vendor/wkgdb/` 二进制要提交且不要改坏。
- 进程内运行时由宿主/启动器设置 `ACADEMIC_*`（含自动启动、数据路径、账号）；`info`/`sanitized()` 可核对脱敏值。
- 如果端口上已有健康 WKGDB，`ensure_started()` 会附着；它不会重启或停止外部实例。排查“数据不是我以为那套”先看 `ACADEMIC_DB_URL` 和 `ACADEMIC_DATABASE_DATA_DIR`。

## 3. 已验证与未覆盖

### 已验证（可复现的主流程）

- 管理员设置当前学期、在教学班排课并改为开放；
- 管理员创建教师账号（关联已有教师人员）并授予教师角色；
- 学生登录看到可选课程并选课（成功写选课记录和审计）；
- 教师录入平时/期末成绩、保存草稿、提交全部；
- 管理员锁定、发布；学生看到已发布成绩、绩点，选课状态变为已完成；
- 已在真实运行的后端实例上通过 Facade/HTTP 调用链走通上述流程，并核对了课表、成绩和审计记录。
- AI 总结：学生、教师、辅导员三角色在隔离库中完成生成并校验权限；AI 客户端用本地假 HTTP 服务覆盖请求/错误/配置脱敏。管理员在应用内“系统运维 → AI 服务配置”保存 Base URL/API Key/模型/启停，保存后立即生效并可测试连接；API Key 只写不读。数据库无配置时才回退 `ACADEMIC_AI_*` 环境变量。
- 教室预约：按座位与整间申请、容量累计、管理员审核/申请人取消、教学排课优先拦截、新排课自动取消冲突预约均有集成测试。
- 行政班课程分配：多教学班一次分配、目标班在籍在读学生自动选课、已选/已完成/已退课处理、容量不足整体回滚、学生自选课时间冲突均有集成测试。
- 教师所属院系外键：新建/查询/学院筛选、旧 department 唯一匹配兼容、非法学院拒绝、CSV `college_code` 导入导出、schema 2→3 隔离库迁移及数据库外键 23503 拒绝均已验证。
- 教室整间预约：同一时段只要已有任意 `pending/approved` 预约或教学排课即拒绝；没有占用时可整间申请，250 人教室容量测试证明不设 100 硬上限，占用座位取实际 `capacity`。
- 自动测试现状见 [testing.md](testing.md)：当前 134 个后端测试方法 + 35 个 HTTP 测试方法；真实 DB 集成需开关与隔离库。

### 未覆盖 / 交接后建议

1. **无 CI 配置**；集成测试默认跳过，需在专用环境加 CI 或定时回归（含真实 WKGDB、CSV 全链、嵌入式启动）。
2. 这里只覆盖后端与 HTTP 网关；其他层的验证不在本手册范围内。
3. 如需“修改学期窗口/教学班信息/排课/容量”等运营功能，当前公开 API 只有有限的状态/聘任/排课新增；建议按业务需求补用例、审计、权限、测试后再开放给调用方。
4. 如需多实例/高可用：目前会话在内存、DB 客户端单会话锁、内嵌数据库进程管理都不是分布式设计；需要先设计共享会话、外部 DB、连接/锁策略，不建议直接把网关起多份。
5. 如需生产部署：补 TLS/反向代理、登录限速、密码策略/首次改密、备份保留策略、日志脱敏审查、监控告警、数据库版本升级流程；当前后端主要面向本地/可信内网交付。
6. 如需扩展导入范围：不要把业务状态机写进 CSV 解析器；应复用 application service 或新增带权限/审计/幂等保护的专用用例。扩展 schema 前先建立迁移机制。
7. 文档/接口漂移检查：改 `interfaces/facade` 或 DTO 后重新生成/校对 [api-reference.md](../../api-reference.md)，并同步 [modules.md](modules.md)、[data-model-and-rules.md](data-model-and-rules.md) 中出现的方法/字段/状态说明。

## 4. 最后确认：不要提交这些

- [ ] 不要提交 `runtime/`、`*.log`、`backup`/export 产物、`__pycache__`、临时测试数据。
- [ ] 不要提交真实口令、会话 token、`.env`/`config.json` 中敏感配置、CSV 里的真实账号口令。
- [ ] 不要修改 `vendor/wkgdb` 发布二进制；升级要走发布包与协议验证。
- [ ] 不要把调用方内部实现耦合进 `academic_backend`；后端接口保持 Facade + DTO 作为稳定契约。
