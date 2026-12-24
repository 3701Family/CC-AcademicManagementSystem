# 运行、配置与运维手册

> 面向：首次搭建开发环境、启动服务、恢复数据或排查业务/运行问题的人。
> 更细的协议和 CSV 规则请配合 [http-api.md](../../http-api.md)、[embedded-wkgdb.md](../../embedded-wkgdb.md)、[csv-import-export.md](../../csv-import-export.md)、[csv-template-guide.md](../../csv-template-guide.md) 阅读。

## 1. 环境要求

- Python 3.10+（Windows 下命令示例使用 PowerShell）。
- 内嵌数据库仅 Windows x64：`vendor/wkgdb/wkgdb-server.exe` 等文件随仓库提供。
- 后端运行不依赖第三方 Python Web 框架或 ORM；HTTP 网关使用标准库 `ThreadingHTTPServer`。
- 如果不用内嵌实例，可设置 `ACADEMIC_AUTO_START_DATABASE=false` 指向外部/远程 WKGDB；对应地址必须符合 WKGDB HTTP/JSON v2 协议，并具备可建表/读写应用表的服务账号。

> 在仓库根目录执行以下命令时，Windows PowerShell 先设置：
>
> ```powershell
> $env:PYTHONPATH = (Get-Location).Path
> ```

## 2. 配置项（全部来自环境变量）

加载入口：`academic_backend/config/settings.py::AppConfig.from_env()`。

| 变量 | 默认 / 说明 |
| --- | --- |
| `ACADEMIC_DB_URL` | 默认 `http://127.0.0.1:12224`；必须是 http(s)://host:port |
| `ACADEMIC_DB_USERNAME` / `ACADEMIC_DB_PASSWORD` | WKGDB **服务账号**；内嵌实例首次启动空数据目录时作为 bootstrap admin。无默认值，需要提供 |
| `ACADEMIC_DB_TIMEOUT_SECONDS` | 默认 10，必须 >0 |
| `ACADEMIC_DB_MAX_RETRIES` | 默认 2，健康检查/连接建立使用，不能为负 |
| `ACADEMIC_DB_DEFAULT_MAX_ROWS` | 默认 1000，单次查询默认上限 |
| `ACADEMIC_SESSION_TTL_SECONDS` | 默认 28800（8 小时），最小 60；应用登录会话 TTL |
| `ACADEMIC_PAGE_SIZE` / `ACADEMIC_MAX_PAGE_SIZE` | 默认 20 / 200；业务服务还会校验 `page_size ≤ max_page_size` |
| `ACADEMIC_AUTO_START_DATABASE` | 默认 true；设为 false 不启动内嵌实例 |
| `ACADEMIC_WKGDB_SERVER_PATH` | 默认 `vendor/wkgdb/wkgdb-server.exe`（自动启动时补齐） |
| `ACADEMIC_DATABASE_DATA_DIR` | 自动启动时默认 `runtime/wkgdb-data`；冷备/恢复需要 |
| `ACADEMIC_WKGDB_STARTUP_TIMEOUT_SECONDS` | 默认 20，启动等待上限 |
| `ACADEMIC_BACKUP_DIR` | 冷备输出根目录；未设置则备份服务不可用；不能位于数据库数据目录内部 |
| `ACADEMIC_EXPORT_DIR` | 报表导出目录；未设置时 `export_report` 会返回 `SERVICE_UNAVAILABLE`，需要时先配置 |
| `ACADEMIC_LOG_LEVEL` | 默认 INFO；DEBUG/INFO/WARNING/ERROR/CRITICAL |
| `ACADEMIC_AI_ENABLED` | 默认 false；开启学生/教师/辅导员 AI 总结功能。关闭时 AI 接口返回 503，不读数据、不发网络请求 |
| `ACADEMIC_AI_BASE_URL` | 默认 `https://api.openai.com/v1`；任何 OpenAI Chat Completions 兼容服务均可，实际请求 `{base_url}/chat/completions` |
| `ACADEMIC_AI_API_KEY` | 默认空；非空时 `Authorization: Bearer`；`repr`/`sanitized()`/`info` 不输出该密钥 |
| `ACADEMIC_AI_MODEL` | 默认 `gpt-4o-mini`；按服务商模型名配置 |
| `ACADEMIC_AI_TIMEOUT_SECONDS` / `ACADEMIC_AI_MAX_OUTPUT_TOKENS` / `ACADEMIC_AI_TEMPERATURE` | 默认 30 秒 / 800（0 表示省略 max_tokens）/ 0.2（0–2） |
| `ACADEMIC_BOOTSTRAP_ADMIN` / `ACADEMIC_BOOTSTRAP_ADMIN_PASSWORD` | 仅 `init-db` 首个管理员使用；也可用命令行参数 |

**AI 服务配置优先在应用页面完成**：管理员登录后进入“系统运维 → AI 服务配置”，填写 Base URL、API Key、模型并启用后保存，立即生效（`system.set_ai_config`），同一页可测试连接（`system.test_ai_config`）。数据库 `ai_service_config` 有记录时覆盖上述 `ACADEMIC_AI_*` 环境变量；没有记录时才把环境变量/默认值作为首次预填回退。API Key 只写不读，页面与 API 不会回显。

**安全规则**：WKGDB 服务账号口令和应用管理员口令是两套不同的口令。不要把口令写进仓库、命令行日志、文档或错误消息；`AppConfig` 的 `repr`/`sanitized()` 不输出口令，`info` 命令可用来核对脱敏配置。

## 3. 首次初始化

### 3.1 准备服务账号

通过环境变量或启动器配置 WKGDB 服务账号。**不要假设任何默认口令**；以当前运行环境/管理员提供为准。

### 3.2 建表、种子和首个管理员

```powershell
python -m academic_backend init-db `
  --admin-username admin `
  --admin-password "<应用管理员口令>" `
  --admin-full-name "系统管理员"
```

行为：

1. 解析配置；按需启动内嵌 WKGDB。
2. `SchemaManager.initialize()` 幂等建 39 张表；`seed_identity_defaults()` 写入内置角色/权限。既有 schema 数据库会自动补建缺失表和索引，并把 `schema.version` 原地升级到 4（不删改旧表数据）：1→2 补建 `class_course_assignment`、`classroom_reservation`；2→3 将 `teacher.department` 自由文本改名为 `legacy_department`，新增 `teacher.college_id` 外键（需分两步 `ADD COLUMN` + `ADD CONSTRAINT`，WKGDB 不支持 ALTER 内联 REFERENCES），按学院名称/编码回填，匹配不到的旧文本保留且 `college_id` 为空；3→4 只补建 `ai_service_config` 表。
3. `ensure_admin()` 校验用户名/口令策略；若同名账号已存在且是有效 admin，则返回原 account_id（不会重置口令）；若账号存在但不是 admin，则报业务规则错误。
4. 结束后关闭本次 DB 客户端并停止自己启动的内嵌实例。
5. 打印 `{status:"initialized", schema_version:4, admin_account_id:...}`。

**不要**在已有数据的生产库随意重复执行 `init-db` 来“重置管理员”；它不会重置已有 admin 的口令。忘记口令应通过已登录的管理员在账号管理中重置。

## 4. 启动方式

### 4.1 Python 进程内使用 Facade

```python
from academic_backend.app import create_backend

backend = create_backend()          # 自动按需拉起内嵌 WKGDB
try:
    # backend.auth.login(...), backend.admin.list_school(...), ...
    ...
finally:
    backend.close()                 # 关 DB 会话，并停止自己启动的内嵌 WKGDB
```

`create_backend()` 构造完成即保证（若配置允许）数据库已健康；`backend.initialize_database(...)` 是单独的显式初始化步骤。

### 4.2 独立 HTTP 网关

```powershell
python -m academic_http --host 127.0.0.1 --port 8080
# 可选: --max-body-bytes 2097152
```

- 默认监听 `127.0.0.1:8080`，请求体上限 1 MB（1,048,576 字节）。
- 首次使用前仍需 `init-db` 建表。网关启动时 `AcademicBackend` 也会按需启动内嵌 WKGDB。
- 所有 Facade 方法：`POST /api/{facade}/{method}`，参数为 JSON；登录取得 `session_token` 后传 `Authorization: Bearer <token>`（或 `X-Session-Token`）。
- 路由清单：`GET /api/routes`（无需登录）；健康：`GET /health`。
- 具体示例和响应格式见 [http-api.md](../../http-api.md) / [academic_http/README.md](../../../academic_http/README.md)。

### 4.3 只检查健康

```powershell
python -m academic_backend health
```

按配置需要会自动启动内嵌实例，命令结束会停止自己启动的实例。输出包含状态、协议版本、恢复状态、limits 和 capabilities。

## 5. 一套正常的学期启动顺序

这是推荐的从零业务配置顺序；对应实体关系和规则见 [data-model-and-rules.md](data-model-and-rules.md)。

1. **基础组织**：创建学院、专业、班级（`admin.create_college/create_major/create_class`）。
2. **人员与账号**：
   - 人员档案：`create_person`；
   - 学生档案：`create_student`（关联 person、学号、专业、当前班级、入学年、学籍状态）；
   - 教师档案：`create_teacher`；
   - 辅导员档案/负责班级：`create_counselor`、`assign_counselor`（需要时）；
   - 账号：`create_account`（选已有人员、用户名、初始口令、角色）；或先 `create_person` 再由注册申请审批产生账号。
   - **教师档案 ≠ 教师登录账号**；只建教师档案不会自动产生可登录账号。要教师录成绩，必须有 role=`teacher` 的账号并关联对应 `person_id`。
3. **教学资源**：创建课程 → 先修关系（如需）→ 新建学期 → 教室 → 开课教学班 → 主讲/聘任教师 → 排课。
4. **学期窗口**：确认选课窗口包含今天、学期 `status=active` 且 `is_current=true`。`create_semester` 后只能用 `update_semester_status` / `set_current_semester`；**要改窗口日期需新建学期或扩展后端用例**，现有 API 不直接更新日期。
5. **开放教学班**：给当前学期的教学班设置有效主讲教师 → 添加不冲突排课 → `update_offering_status` 到 `open`。
6. **验证学生端**：学生账号登录后 `available_courses` 应显示；`enroll` 前会再次校验窗口/学籍/先修/容量/状态。
7. **成绩流程**：教师 `enter_grades` → `submit_grades` → 管理员 `lock_grades` → `publish_grades` → 学生 `grades` 看到 `published`，选课状态变 `completed`。

### 常见“课建了但学生选不了”的检查令

1. 教学班是否属于**当前学期**（不是仅有 `is_current` 的 code 看起来对，而是 `semester_id` 一致）？在开课列表核对“学期”列。
2. 该学期 `status=active` 且 `is_current=true`；该学期选课窗口是否包含今天？旧的 `selection_start/end` 过期就选不了。
3. 教学班是否 `open`（不是 `draft/closed/finished/cancelled`）？
4. 有没有有效主讲教师、是否已有排课？
5. 学生学籍 `status` 和 `study_status` 都 active 吗？先修满足吗？容量满了吗？
6. 是否已经 `completed`（不能重复选）；只是 `dropped` 可以重选；`enrolled` 调用会 unchanged。
7. 学生端 `available_courses` 默认只看当前学期；API 显式传 `semester_id` 可以预览其他学期的开放教学班，但 `enroll` 仍会按该学期的窗口/状态校验。
8. 如果调用方显示“选了但报错”，看返回的业务错误原文，不要只查列表是否显示；列表筛选与 `enroll` 的校验点并不完全相同（见 [data-model-and-rules.md](data-model-and-rules.md) 第 4 节）。

## 6. CSV 导入导出

- CSV 是管理员的基础数据导入工具：15 个数据集（colleges、majors、classes、persons、accounts、counselors、teachers、students、courses、prerequisites、semesters、classrooms、offerings、offering_teachers、schedules）。
- 推荐顺序（也是引用顺序）：

```text
colleges → majors → classes → persons → accounts → counselors → teachers
→ students → courses → prerequisites → semesters → classrooms
→ offerings → offering_teachers → schedules
```

- 入口：
  - Python：`backend.admin.list_csv_datasets()`, `export_csv(...)`, `import_csv(...)`（或经 HTTP 通用 JSON 路由 `/api/admin/export_csv`、`/api/admin/import_csv`）。
  - Python 压缩包：`backend.admin.import_csv_archive(token, CsvArchiveImportRequest(archive=zip_bytes, mode="skip_existing"))`。
  - HTTP 文件：`GET /api/csv/datasets`、`GET /api/csv/export/{dataset}?template=1`、`POST /api/csv/import/{dataset}?mode=skip_existing|fail_existing`；需要管理员 Bearer 令牌和 CSV 内容类型。
  - HTTP 压缩包：`POST /api/csv/import-archive?mode=skip_existing|fail_existing`，`Content-Type: application/zip` 上传 ZIP；通用 JSON `/api/admin/import_csv_archive` 传 base64 的 `archive` 字段也可以。
- 语义：
  - 导入只创建新记录，不更新已有记录；自然键重复时 `skip_existing`（默认）跳过或 `fail_existing` 记为错误。
  - 行级错误返回行号/字段/原因，最多返回前 1000 条，`errors_truncated` 表示截断情况。
  - **不是全量原子事务**：单行失败不会回滚之前已成功的行。导入前应备份，按汇总核对 `created/skipped/error`。
  - ZIP 压缩包会按依赖顺序自动处理，不依赖条目顺序；文件名取 basename、大小写不敏感并接受常见英文单数名（`Student.csv`→`students`）、系统导出名（`students-20261224-120000.csv`）和模板名（`students-template.csv`）。未知 CSV 文件名、重复数据集、非法路径、加密和超限（256 条、单文件 16 MiB、总解压 64 MiB）会在导入前整包拒绝。
  - 压缩包内文件级失败（缺列、空 CSV、非法 UTF-8）只在 `files[].status="failed"` 中报告，其余文件继续；单文件逐行错误则 `status="completed_with_errors"`。`completed_files`、`failed_files`、`created_rows`、`error_rows` 在根结果汇总，逐行详情在 `files[].result.errors`。参见 [csv-import-export.md](../../csv-import-export.md)。
  - 导入的字段、默认值、枚举和例子见 [csv-template-guide.md](../../csv-template-guide.md)；列定义/接口细节见 [csv-import-export.md](../../csv-import-export.md)。
- 不要用 CSV 走选课、成绩、学生评价；那些必须走对应业务 Facade 以经过状态机/权限/审计。

## 7. 备份、恢复与清理

### 7.1 冷备（必须停 WKGDB）

`BackupService.create_cold_backup` 会检查 `database_reachable()`；正在运行会报 `冷备前必须先停止 WKGDB 服务`。内嵌实例的标准顺序（进程内代码）：

```python
backend.embedded_database.stop()
try:
    info = backend.system.trigger_backup(admin_token, BackupRequest(note="..."))
finally:
    backend.embedded_database.ensure_started()
```

- `trigger_backup` 本身要求管理员会话，且冷备需要数据目录和 `ACADEMIC_BACKUP_DIR` 配置。
- 只停止自己启动的内嵌实例；外部 WKGDB 必须由外部管理员停机，再在应用层触发。远端数据库不能靠本地 `stop()` 冷备，应用备份服务只适用于本地 WKGDB 数据目录。
- 备份包含目录清单、校验和；`verify_backup` 校验完整性。`list_backups` 查看。

### 7.2 恢复

1. 先 `backend.embedded_database.stop()`（外部实例另行停）。
2. 管理员 `restore_backup(..., RestoreRequest(confirm=True, ...))`；**必须显式 `confirm=True`**，且服务会先验证备份。
3. 恢复后再 `ensure_started()`；核对健康、登录、关键业务数据。
4. 恢复失败时保留原目录/备份，不要手工覆盖正在运行的数据库目录。

### 7.3 清理

`backend.system.run_cleanup(admin_token, CleanupRequest(...))`：

- 只允许白名单过程表：`idempotency_record`、`export_task`、`registration_request`、`role_request`；
- `retention_days` 范围 1–3650；非 dry-run 必须填写 `reason`；
- 支持 `dry_run`；每次执行写 `cleanup_batch` 和审计；
- 核心成绩、选课、审计、人员、历史开课/排课不会被清理。清理前建议冷备，先 dry-run 看 `scanned_count`。

## 8. 数据、日志和运行目录

| 内容 | 默认位置 / 配置 |
| --- | --- |
| 开发仓库内嵌 WKGDB 数据 | `runtime/wkgdb-data`（`ACADEMIC_DATABASE_DATA_DIR`），已被 `.gitignore` 忽略 |
| 内嵌 WKGDB 最近启动日志 | `runtime/wkgdb-server.log` |
| 备份 | `ACADEMIC_BACKUP_DIR`（必须显式/启动器配置） |
| 报表导出 | `ACADEMIC_EXPORT_DIR` |
| WKGDB 发布二进制 | `vendor/wkgdb/`（应随仓库提交） |

不要提交 `runtime/`、备份、日志或任何含账号/口令的本地文件。

## 9. 常见故障与排错顺序

| 现象 | 先查 / 处理 |
| --- | --- |
| 启动时 `SERVICE_UNAVAILABLE` / 无法连接 DB | 看 `ACADEMIC_DB_URL`、服务账号、`wkgdb-server.log`；确认 `vendor/wkgdb/wkgdb-server.exe` 存在；端口已有健康实例时会附着，不抢占 |
| `DATABASE_ERROR` / 会话失效 | `WkgDbClient` 是长会话 + 重连逻辑；重启/恢复后旧会话不可用；重新登录；不要手工编辑 DB 目录 |
| 登录返回“用户名或密码错误” | 账号/口令问题或账号 disabled；口令区分大小写；`ACADEMIC_DB_*` 服务账号不是应用管理员账号 |
| 刚重启后所有人都要重新登录 | 预期：会话 `AuthSessionStore` 在内存，重启会失效；数据不受影响 |
| 管理员账号被锁/忘记口令 | 用另一个有效管理员重置；确保至少一个 active admin；不要直接改 DB 密码哈希 |
| 学生看不到课 | 按第 5 节的检查令：学期是否当前/active、窗口、教学班 open、教师/排课、学籍、先修、容量 |
| 学生可见但 `enroll` 被拒 | 读业务错误（BusinessRule），检查窗口是否过期、学制、容量、先修、已 selected/completed |
| 教师看不到教学班/改不了成绩 | 教师账号是否 role=teacher、是否关联正确 person/teacher；是否本人主讲或聘任；成绩是否 locked/published（需走修改申请） |
| 管理员锁定/发布报错 | 检查全部在读学生是否已录入并提交/已锁定；空教学班不能锁；按提示修正后重试 |
| 排课保存时报冲突 | 教室是否同一时段已占、教师是否同一时段已占；检查周次/节次重叠，而非只比较起始节 |
| CSV 导入大量错误 | 先看 `errors` 行号字段；是否自然键重复、引用未先导入；按推荐顺序；导入非原子，先备份 |
| CSV 导入正常但后续查不到 | CSV 只导入 15 个管理员数据集；是否引用状态/学期 current 等业务条件；查看具体查询和过滤条件 |
| 冷备报“必须先停止 WKGDB” | 先 `backend.embedded_database.stop()`；外部 DB 另行停机；完成后重启；需要 `ACADEMIC_BACKUP_DIR` |
| HTTP 请求被体量拒绝 | 默认 1 MB；提高 `--max-body-bytes` 或拆分；网关只支持 http(s) body，保证 UTF-8/Content-Type |

## 10. 版本升级与回滚注意

- 当前 `schema_meta` 为版本 1；升级涉及表结构时，先冷备，再在副本上验证 `SchemaManager` 和迁移脚本。仓库目前没有自动迁移框架。
- 升级内嵌 WKGDB 时核对 `vendor/wkgdb` 发布文件与 [Communication-Protocol-v2.md](../../Communication-Protocol-v2.md)，不要混用旧数据目录不备份。
- 任何改变 Facade 签名/DTO 的升级，应同时更新 [api-reference.md](../../api-reference.md) 与所有调用方；否则序列化或路由会失败。
- 回滚时优先回滚代码并恢复冷备，不要用旧版本直接打开新 schema 数据目录。
