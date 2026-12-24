# 测试、验收与验证记录

## 1. 自动测试入口

在仓库根目录执行：

```powershell
$env:PYTHONPATH = (Get-Location).Path

# 后端全部测试（未设置集成开关时，真实 WKGDB 集成用例会跳过）
python -m unittest discover -s academic_backend/tests -p "test_*.py" -v

# HTTP 网关测试（假 Facade/临时 HTTP 服务，不需要 WKGDB）
python -m unittest discover -s academic_http/tests -p "test_*.py" -v
```

只跑领域单测：

```powershell
python -m unittest discover -s academic_backend/tests/domain -p "test_*.py" -v
```

当前静态统计：**后端测试方法 134 个，HTTP 网关测试方法 35 个**。不同环境会按下面的条件跳过部分用例，因此“运行了多少”可能少于 134。

2026-12-24 的 CSV ZIP 批量导入变更验证：在隔离的内嵌 WKGDB 上，后端完整套件 **105 个测试通过**；HTTP 网关完整套件 **35 个测试通过**。其中新增 ZIP 解析单测 11 个、真实数据库集成测试 6 个、HTTP/base64 相关测试 3 个；没有使用开发机上的演示数据库。

同日的 AI 总结、教室预约、行政班课程分配变更验证：在隔离的内嵌 WKGDB（空数据目录、独立空闲端口）上，后端完整套件 **127 个测试通过**；HTTP 网关完整套件 **35 个测试通过**。新增 AI 客户端单测 5 个、AI 三角色集成测试 5 个、教室预约集成测试 4 个、行政班课程分配集成测试 6 个、教室预约领域规则单测 2 个；均未使用开发机演示数据库，临时目录已清理。

后续修正验证（教师所属院系外键、整间活动独占规则、教室容量无硬上限）：在隔离的内嵌 WKGDB 上，后端完整套件 **130 个测试通过**，HTTP 网关 **35 个测试通过**。新增教师学院外键/旧文本兼容测试 1 个、教师 CSV `college_code` 关联测试 1 个、整间活动需完全空档且 250 人实际容量测试 1 个。另在独立临时库模拟了 schema 2 → 3 迁移：旧 `teacher.department` 文本匹配学院后回填 `college_id`，未匹配文本保留在 `legacy_department`，并验证数据库外键对非法 `college_id` 返回 `23503`；未使用或修改开发机演示数据库。

应用内 AI 服务配置验证：schema 升级到 4 后，在隔离的内嵌 WKGDB 上后端完整套件 **134 个测试通过**，HTTP 网关 **35 个测试通过**。新增 AI 设置集成测试 4 个，覆盖管理员保存/读取配置、密钥不回显、留空保持/清除密钥、权限与参数校验、保存后运行期立即读取新配置、连接测试使用已保存配置并写审计。未调用真实外部模型，连接测试使用 mock 客户端。

## 2. 环境开关与隔离要求

### 2.1 真实 WKGDB 的用例

以下集成测试用例需要 `ACADEMIC_RUN_INTEGRATION=1`（`tests/integration/test_academic.py`、`test_csv_transfer.py`、`test_csv_archive.py` 等）：

```powershell
$env:ACADEMIC_RUN_INTEGRATION = "1"
$env:ACADEMIC_DB_URL = "http://127.0.0.1:12224"
$env:ACADEMIC_DB_USERNAME = "<WKGDB 服务账号>"
$env:ACADEMIC_DB_PASSWORD = "<WKGDB 服务账号口令>"
# 如果使用已启动的外部 WKGDB，可显式关闭自动启动，避免启动仓库内嵌实例：
$env:ACADEMIC_AUTO_START_DATABASE = "false"
```

**必须使用可丢弃的测试数据库/测试数据目录**。集成测试会执行建表/种子/写业务数据，可能覆盖或清理其中数据；不要指向演示数据、你的实际学期数据或任何要保留的数据库，也不要拿真实管理员口令来跑测试。`test_csv_transfer.py` 覆盖 15 个数据集的单表导入/导出/模板/重复模式和权限；`test_csv_archive.py` 覆盖 15 个表打包 ZIP 的逆序条目、依赖排序、逐文件失败继续、重复模式和非管理员拒绝，两者都需要真实 WKGDB。

> 运行前确认数据库 URL 指向哪一套数据目录。`runtime/wkgdb-data` 是当前开发机的运行时数据，不应作为测试垃圾场；建议用独立空闲端口/临时数据目录启动一套专用 WKGDB。

### 2.2 内嵌 WKGDB 生命周期测试

`academic_backend/tests/integration/test_embedded_database.py`：

- 仅在 Windows 且存在 `vendor/wkgdb/wkgdb-server.exe` 时运行；
- 在仓库 `runtime/` 下创建**临时目录**（`TemporaryDirectory`），使用空闲端口，验证 `create_backend()` 自动启动、建表、初始化和 `close()` 自动停止；
- 不依赖外部 WKGDB，不需要 `ACADEMIC_RUN_INTEGRATION` 开关；
- 它会产生临时数据目录并自动清理；如果异常中止，检查 `runtime/embedded-test-*` 是否留下，可确认后清理。

### 2.3 HTTP 网关测试

`academic_http/tests/` 的 35 个方法使用假 Facade/临时 server，不需要数据库：

- `test_codec.py`：JSON ↔ dataclass/Enum/date/Decimal/嵌套类型、base64→bytes 等转换；
- `test_router.py`：Facade 方法发现、目录、参数路由、错误/权限边界；
- `test_server.py`：HTTP 路径、认证头、请求体上限、统一响应 envelope、CSV 文件上传/下载、ZIP 压缩包上传接口、CORS 等。
- `support.py` 是测试夹具，不属于生产入口。

## 3. 测试分布（当前代码）

| 文件 | 主要覆盖 |
| --- | --- |
| `tests/test_skeleton.py` | 应用入口、配置/错误/DTO 基础契约 |
| `tests/test_db_adapter.py` | WKGDB HTTP 适配器/协议错误翻译等 |
| `tests/test_backup.py` | 备份服务目录/校验相关基础逻辑 |
| `tests/test_csv_archive.py` | ZIP 解包规划：依赖排序、大小写/单数别名、子目录、忽略元数据、未知/重复数据集、路径穿越、大小/条目上限（不依赖数据库） |
| `tests/test_ai_client.py` | OpenAI Chat Completions 兼容请求形状、URL/鉴权、超时/HTTP/非法响应映射、AI 配置解析和密钥脱敏（本地假 HTTP 服务，不依赖数据库） |
| `tests/domain/test_academic_rules.py` | 加权、绩点、选课/成绩状态机、先修、评价 |
| `tests/domain/test_teaching_rules.py` | 学期/开课状态、日期窗口、权重、排课冲突 |
| `tests/domain/test_identity_rules.py` | 用户名/口令/角色、账号可登录、申请审核 |
| `tests/domain/test_organization_rules.py` | 组织编码、年份、归属/学籍规则 |
| `tests/domain/test_reporting_rules.py` | 分数段、阈值、预警、奖学金、饱和度/利用率 |
| `tests/integration/test_academic.py` | 选课/退课/成绩/发布/修改申请/评价等完整用例 |
| `tests/integration/test_identity.py` | 登录、注册/角色申请、审批、RBAC、审计 |
| `tests/integration/test_organization.py` | 组织、人员档案、学生归属/辅导员负责；教师所属院系外键、学院筛选、旧 department 唯一匹配兼容与非法学院拒绝 |
| `tests/integration/test_teaching.py` | 课程、先修、学期、开课、排课、教师聘任 |
| `tests/integration/test_reporting.py` | 报表、统计口径、辅导员范围等 |
| `tests/integration/test_system.py` | 配置、阈值、清理、备份接口/权限等 |
| `tests/integration/test_db_access.py`、`test_schema.py` | DB 访问与 schema 初始化/约束 |
| `tests/integration/test_embedded_database.py` | 内嵌 WKGDB 自动启动/停止 |
| `tests/integration/test_csv_transfer.py` | 15 个 CSV 数据集导入导出、模板、重复模式、权限；教师 CSV 通过 `college_code` 写入学院外键 |
| `tests/integration/test_csv_archive.py` | 全部 15 个数据集打包 ZIP 后合并导入、逐文件汇总、重复模式、坏文件继续、非管理员/坏模式拒绝 |
| `tests/integration/test_ai_summary.py` | 学生/教师/辅导员 AI 总结的数据范围、上下文脱敏、审计、管理员纯角色不能冒用 |
| `tests/integration/test_ai_settings.py` | 管理员在应用内保存/读取 AI 服务配置、密钥不回显、留空/清除密钥、权限与参数校验、配置立即生效、连接测试与审计 |
| `tests/integration/test_classroom_reservation.py` | 按座位与整间申请、待审/已批占用座位、容量冲突、整间活动必须无任何占用/教学任务、250 人实际容量不设 100 硬上限、审核/取消及权限、教学排课优先与新增排课自动取消预约 |
| `tests/integration/test_class_course_assignment.py` | 按行政班全员自动选课、多教学班、已有选课/已退课、容量整体回滚、管理员权限、学生自选课时间冲突 |
| `academic_http/tests/test_codec.py`、`test_router.py`、`test_server.py` | HTTP 网关编解码、路由、认证、body 限制、CSV 文件接口、CORS |

## 4. 已验证的主路径（后端验收脚本）

以下流程在真实运行的后端实例上实际走通过，可用 HTTP 网关或 Python Facade 重放。验收对象是 Facade 返回值、数据库状态和审计记录，不依赖某个界面；`audit_id` 数字会随数据库状态变化，不要求与当时一样。

### 4.1 准备

1. `auth.login` 管理员成功；用 `admin.get_current_semester` 确认当前学期 `status=active` 且 `is_current=true`，选课窗口包含当天。
2. 至少有一名学生（`student` 档案关联有效账号）和一名教师（`teacher` 档案关联 person）。
3. 教师 role=teacher 的账号已经存在且与教师人员的 `person_id` 对应。若只有教师档案没有登录账号，教师无法登录教师服务；这通常是“建了教师却没录成绩”的原因。

### 4.2 管理员：开课与开放

1. 在当前学期用 `admin.create_offering` 创建/确认一个教学班（对应 `course_offering`），设置容量、成绩权重、主讲教师。
2. 用 `admin.create_schedule` 给它添加排课（如周一第 1–2 节、1–16 周、某教室），再用 `admin.list_schedules` 确认排课记录数 >0。
3. 用 `admin.update_offering_status` 把状态从草稿改为“开放中”，记录返回的审计编号。
4. 预期：`admin.list_offerings` 在当前学期能找到该班；教师的 `teacher.list_offerings` 能看到它；学生 `student.available_courses` 的默认结果中出现它。

### 4.3 学生：选课

1. `student.available_courses` 返回目标教学班后，调用 `student.enroll`。
2. 预期：返回成功并带审计编号；教学班已选人数 +1；`student.selected_courses` 里选课状态为 `enrolled`，成绩状态为 `draft`（`grade` 行同时创建）。
3. 再次提交同一选课（同幂等键或已 enrolled）不应重复占用名额；预期 `unchanged` 或幂等返回。
4. 容量满/窗口过期/未 active 学籍/先修不满足时应由业务校验拒绝，而不是只在调用方隐藏。

### 4.4 教师：录成绩并提交

1. 用 `teacher.list_offerings` / `teacher.roster` 确认本教学班及学生名单。
2. 调用 `teacher.enter_grades` 录入平时、期末成绩（0–100）；例如平时 86、期末 92、权重 40%/60% → 总评 **89.60**。
3. 预期：成绩状态保持 `draft`、总评和绩点回写；记录审计编号。
4. 调用 `teacher.submit_grades` → 所有在读学生成绩均录入才成功，状态变 `submitted`；记录审计编号。

### 4.5 管理员：锁定并发布

1. `admin.lock_grades` → 成绩状态 `locked`，审计编号。
2. `admin.publish_grades` → 成绩状态 `published`，本教学班选课记录转 `completed`，审计编号。
3. 预期：`student.grades` 出现该课程及最终成绩，状态为“已发布”，选课状态为“已完成”。

### 4.6 学生：查看最终成绩

1. 调用 `student.grades` 查询本人成绩。
2. 预期：总评=平时×40%+期末×60%（按实际权重），绩点与 [data-model-and-rules.md](data-model-and-rules.md) 第 5 节一致；例如 89.60 → 绩点 3.70。
3. 调用 `student.timetable` 应包含排课信息（如周一第 1–2 节、B201、1–16 周、任课教师）。
4. 学生无法再直接修改成绩；如需更正，教师/管理员走 `grade_change` 申请，不能绕开状态机直接改库。

### 4.7 负向与边界验收建议

- 非当前学期的开放教学班不应出现在学生默认可选列表；即使显式传 `semester_id` 查到，提交也会被选课窗口拒绝。
- 非本人教学班/班级访问应被权限拒绝（教师只能看本人教学班，辅导员只能看负责班级，学生只能看本人）。
- 教师未提交/未录完就锁定应被拒；未锁定就发布应被拒；发布后教师直接录入应被拒。
- 同一账号重复创建、同一教学班同 section 重复、同一学生重复选课应由业务规则或唯一约束兜底拒绝。
- 排课与另一教学班同教室或同教师、时间区间重叠应被拒。
- 备份未停 WKGDB 应被拒；恢复必须 `confirm=True` 且通过校验；清理非白名单表应被拒。

## 5. 与文档/接口的一致性检查

- 修改 Facade 方法/参数后：跑 `academic_http/tests`，并检查 `GET /api/routes` 的目录输出；同步更新 [api-reference.md](../../api-reference.md)。
- 修改 DTO 字段后：跑 HTTP codec tests 和受影响的后端集成 tests；检查调用方字段（DTO 字段名是 JSON 契约）。
- 修改 schema 后：跑 `test_schema.py` 和所有相关集成测试；同时确认 `schema_meta`/初始化路径和备份恢复演练。
- 修改业务规则后：必须同时有 domain 单测（对应 `tests/domain/`）和至少一个 application/集成用例证明端到端效果。

## 6. 尚未自动化/需要注意的覆盖边界

- 当前没有 CI 配置文件；自动测试是本地命令，真实 WKGDB 集成默认跳过。交接后建议在专用测试机/隔离库上加 CI 或定时验证。
- 这里的 134 + 35 个测试只覆盖后端和 HTTP 网关；其他层的验证不在本手册范围内。
- 主流程已手工走通，但不要将这次演示用数据库当作可重复测试 fixture；测试 fixture 应自行建库/清理。
- 并发性能、跨进程访问和多实例共享会话不是当前自动测试重点；设计上当前是单进程模块化单体，会话在进程内存。
- 长周期留存清理、真实生产规模的报表准确性需要上线前用备份副本另做数据验收；代码层已有单测/集成覆盖的规则以测试文件为准。
