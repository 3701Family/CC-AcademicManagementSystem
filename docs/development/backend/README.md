# 后端开发交接手册

> 本手册只覆盖后端：`academic_backend/`、`academic_http/`、`academic_wkgdb/`、`vendor/wkgdb/`。前端交接不在本目录。
>
> 文档基线：`develop` 分支的 2026-12-24 快照。后端 Python 包版本 `0.1.0`，数据库 `schema_version = 4`。
> 如果本文的数字、方法名与代码不一致，以当前代码、自动生成的 [API 参考](../../api-reference.md) 和测试为准。

## 先读这一页

这是一个 **Python 模块化单体**，不是微服务：

```text
HTTP 客户端 / 后端嵌入式宿主 / 自动化脚本
          │  Python Facade 或 HTTP JSON
          ▼
academic_backend.interfaces.facade       总门面 AcademicBackend 下的 7 个分门面
          ▼
academic_backend.application             用例编排、权限校验、事务、幂等、审计
          ├── domain                      纯实体和业务规则（无 I/O）
          ├── infrastructure.repositories 写模型、查询、映射
          └── infrastructure.query_services 只读视图、聚合、DTO
          ▼
WkgDbClient（HTTP 适配器）→ WKGDB HTTP/API v2 → 内嵌或外部 WKGDB
```

- **启动与装配**：`academic_backend/app.py` 的 `create_backend()` / `AcademicBackend`。构造完成后会按需调用 `EmbeddedWkgDb.ensure_started()` 自动拉起内嵌 WKGDB。
- **对调用方**：只暴露 `auth / student / teacher / admin / counselor / reporting / system` 七个 Facade、DTO 和统一错误模型；业务规则不能下放到调用方。
- **对数据库**：只用 `WkgDbClient` 访问 WKGDB 的 HTTP/JSON 接口，不直接打开数据库文件。WKGDB 的启动参数和二进制属于运行时，不要在业务代码里硬编码。
- **长期数据**：核心学业、历史、审计记录不做硬删除；清理服务只处理白名单中的过程/临时数据。
- **独立网关**：`academic_http/` 把 Facade 自动映射成 HTTP JSON 路由，不修改后端业务代码，也不绕过 Facade 直连数据库。

## 数量速查

| 项目 | 当前值 |
| --- | ---: |
| 数据库表 | 39（含 `schema_meta`） |
| 对外 Facade | 7 |
| 对外公开方法 | 151 |
| AdminFacade 方法 | 84（身份 21、组织 21、教学 23、成绩审批 4、报表 7、CSV 4、教室预约 2、行政班分配 2） |
| 后端测试方法 | 134 |
| HTTP 网关测试方法 | 35 |
| 后端运行期第三方 Python 依赖 | 0（标准库 + 内嵌 WKGDB 可执行文件） |

Facade 方法数来自当前 `academic_backend/interfaces/facade/*.py`；测试数为 `test_*.py` 中 `def test_` 的静态统计。完整方法签名、返回 DTO 和参数名以 [api-reference.md](../../api-reference.md) 为准。

## 已实现的后端能力

- **身份与权限**：人员—账号分离；账号启用/停用；角色与权限；注册申请、角色申请审批；登录、登出、改密；会话内存存储；RBAC 授权；管理操作审计。
- **组织与人员**：学院、专业、班级、教师、辅导员、学生、班级归属变更、辅导员负责班级。当前归属/负责有历史和唯一性约束；教师所属院系为 `teacher.college_id → college.college_id` 外键（`legacy_department` 仅保留旧数据兼容文本），列表可按学院筛选。
- **教学资源**：课程、先修关系、学期、教室、开课教学班、主讲及聘任教师、排课（教室与教师时间冲突检查）、学期状态与当前学期。
- **学业过程**：选课/退课（容量、先修、时间窗口、学籍状态、幂等）；成绩录入、提交、锁定、发布；已锁定/已发布成绩的修改申请与审批；课程评价；成绩加权、绩点、及格与统计口径。
- **AI 总结**：学生/教师/辅导员基于本人可见数据调用摘要；按 OpenAI Chat Completions 协议接入任意兼容模型服务，管理员在“系统运维 → AI 服务配置”页面保存服务地址、API Key、模型并测试连接，保存后立即生效；密钥不回显、模型错误统一为 503、生成写审计。启动环境变量仍是有数据库记录前的回退。没有管理员 AI 总结门面，管理员单独角色不能冒用学生/教师/辅导员总结。
- **教室预约**：教学任务优先；学生在空档按座位申请自习，也可以整间申请活动；整间活动只允许申请时段内没有任何 `pending/approved` 预约且没有教学排课的教室；学生、教师、辅导员均可申请，按教室实际容量/时段占用防冲突（不设 100 等容量硬上限），管理员审核、申请人取消；新排课自动取消冲突预约。
- **行政班课程分配**：管理员按行政班一次分配多个教学班课程，给目标班当前在籍在读学生自动选课；强制预置不检查选课窗口/先修/个人时间冲突但受容量硬约束；学生仍可退课；学生自选课增加同时间排课冲突检查，同类替代课程自然互斥。
- **查询与报表**：学生/教师课表、班级学生与归属、选课报表、课程饱和度、教师授课与工作量、教室占用、Top N、成绩分段、学业预警、奖学金候选、班级报表、报表导出。
- **系统运维**：健康与恢复状态、配置字典、规则阈值、导出任务、冷备/校验/恢复、受控清理与清理批次。
- **数据交换**：15 个管理员基础数据集的 CSV 导出、模板、单表导入；另有 ZIP 压缩包批量导入，按数据集依赖顺序逐个解析、返回逐文件结果并带资源上限（逐行错误、自然键判重、部分成功语义）。有 Python Facade、HTTP JSON 与 HTTP 文件上传/下载入口。
- **运行方式**：Windows x64 内嵌 WKGDB 自动启动/停止与数据保留；可切换外部/远程 WKGDB；独立 `python -m academic_http` 网关；`python -m academic_backend init-db / health / info` 入口。

## 文档地图

| 文档 | 回答什么问题 |
| --- | --- |
| [architecture.md](architecture.md) | 分层与依赖方向是什么？启动、读路径、写路径、事务、权限、审计如何串起来？新增功能该放哪一层？ |
| [modules.md](modules.md) | 每个包/服务/基础设施类的职责、关键文件和关键方法是什么？哪段代码在做什么？ |
| [data-model-and-rules.md](data-model-and-rules.md) | 39 张表如何分组？重要唯一约束、状态机、选课/成绩/绩点/阈值规则是什么？ |
| [operations.md](operations.md) | 如何初始化、启动、配置、导入 CSV、日常排障、冷备恢复？数据与日志在哪里？ |
| [testing.md](testing.md) | 测试怎么跑？哪些要真实 WKGDB？哪些路径已验证？手工验收怎么做？ |
| [handover-checklist.md](handover-checklist.md) | 接手时必须知道的坑、当前限制、容易改坏的地方、建议的后续改进是什么？ |
| [special-features.md](../../special-features.md) | AI 总结、教室预约、行政班课程分配：配置、接口、规则和迁移说明（仅后端）。 |

## 推荐阅读顺序

1. 本页 → [architecture.md](architecture.md)（先建立分层和数据流地图）。
2. 打开 `academic_backend/app.py`、`interfaces/facade/auth.py`、`interfaces/dto/common.py` 和 `interfaces/errors/models.py`。
3. 读一个完整写用例：`application/auth/service.py` 的 `login`，再看 `application/student/service.py` 的 `enroll`。
4. 读一个读用例：`infrastructure/query_services/reporting_queries.py` 的 `enrollment_report`。
5. 对照 [data-model-and-rules.md](data-model-and-rules.md) 和 `infrastructure/db_adapter/schema.py`。
6. 需要跑起来或排障时看 [operations.md](operations.md)；准备改代码前看 [handover-checklist.md](handover-checklist.md)。

## 代码地图（最短版本）

```text
academic_backend/
  app.py                     AcademicBackend：依赖装配、initialize_database、close
  bootstrap.py               DatabaseInitializer：建表、内置权限、首个管理员
  __main__.py                init-db / health / info CLI
  config/                    AppConfig、路径、日志、字典
  domain/                    academic / identity / organization / teaching / reporting 的实体与纯规则
  application/
    auth/                    登录、登出、当前用户、改密、注册/角色申请
    admin/                   AdminService + OrganizationAdminService + TeachingAdminService
                              + AcademicAdminService + CsvTransferService
                              + CsvArchiveImportService
    ai/                      AiSummaryService：OpenAI 兼容模型总结（学生/教师/辅导员）
    classroom/               ClassroomReservationService：教室占用、审核、教学优先取消
    class_assignment/        ClassCourseAssignmentService：行政班批量自动选课
    student/                 选课、退课、成绩、评价、课表、归属
    teacher/                 本人教学班、名单、成绩、修改申请、统计
    counselor/               本人负责班级、班级学生、预警、奖学金候选、报表
    reporting/               校级报表与阈值提供器
    system/                  健康、配置、阈值、清理、备份恢复
  infrastructure/
    db_adapter/              WKGDB HTTP 客户端、错误翻译、schema、SchemaManager
    ai/                      OpenAI Chat Completions 兼容客户端
    repositories/            各域写模型与行到领域对象的映射
    query_services/          各域只读视图/聚合
    unit_of_work/            事务会话包装，绑定一次事务的 Repository/Query
    security/                密码哈希、会话、RBAC、幂等
    audit/ backup/ cache/ export/ retention/
  interfaces/
    facade/                  7 个分门面：薄封装、参数路由到 application
    dto/                     frozen dataclass DTO、通用分页/操作结果/序列化
    errors/                  统一错误码与 AppError 体系
  tests/                     领域单测、集成测试、嵌入式启动测试
academic_http/               基于标准库 ThreadingHTTPServer 的独立 HTTP 网关
academic_wkgdb/              EmbeddedWkgDb：内嵌 WKGDB 启动、探测、停止、退出清理
vendor/wkgdb/                WKGDB Windows x64 发布包（原样随仓库交付）
docs/development/backend/    本交接手册（仅后端）
```

## 5 分钟确认环境

在仓库根目录（当前为 `D:\Project\DatabaseClassWork\CC-AcademicManagementSystem`）执行：

```powershell
$env:PYTHONPATH = (Get-Location).Path
python -m unittest discover -s academic_backend/tests -p "test_*.py"
python -m unittest discover -s academic_http/tests -p "test_*.py"
python -m academic_backend info
```

- 上面两套测试不设置 `ACADEMIC_RUN_INTEGRATION=1` 时，需要真实 WKGDB 的集成测试会自动跳过；Windows 且存在 `vendor/wkgdb/wkgdb-server.exe` 时，内嵌 WKGDB 的临时目录测试仍会运行。
- `info` 只打印脱敏配置，不会打印 WKGDB 口令或应用管理员口令；`health` 会按需启动内嵌 WKGDB，具体见 [operations.md](operations.md)。
- 更完整的测试命令、真实数据库的隔离要求和手工验收见 [testing.md](testing.md)。

## 与 canonical 文档的关系

这些文件仍是更细的单一主题文档，交接时不需要重复维护它们的内容：

| 主题 | 权威文档 |
| --- | --- |
| 全部 Facade / HTTP 方法签名 | [docs/api-reference.md](../../api-reference.md) |
| HTTP 网关传输协议、令牌、信封、CSV 文件接口 | [docs/http-api.md](../../http-api.md) / [academic_http/README.md](../../../academic_http/README.md) |
| CSV 数据集、列、导入顺序、模式和审计 | [docs/csv-import-export.md](../../csv-import-export.md) |
| CSV 模板逐列填写指南 | [docs/csv-template-guide.md](../../csv-template-guide.md) |
| AI 总结、教室预约、行政班课程分配 | [docs/special-features.md](../../special-features.md) |
| 内嵌 WKGDB 的运行、配置、冷备与外部数据库 | [docs/embedded-wkgdb.md](../../embedded-wkgdb.md) |
| WKGDB HTTP/JSON 通讯协议 | [docs/Communication-Protocol-v2.md](../../Communication-Protocol-v2.md) |
| 原始后端架构设计稿 | [docs/学业管理系统后端架构.txt](../../学业管理系统后端架构.txt) |

本目录是**交接视角的总览与索引**：把架构、模块、数据规则、运行和验证串成一份可执行的工作说明；上面的规范文档在细节上优先。若后续改动了 Facade 签名、数据表或运行配置，请同步更新本目录和对应规范文档。

## 改后端前必须遵守的八条纪律

1. **业务规则放 domain，用例编排放 application，基础设施只做技术实现。** 不要把权限、状态机或成绩计算写进 HTTP 层或 SQL 拼装代码。
2. **写操作必须有事务边界。** 使用 `with self._uow.write() as uow:`；Repository 和 QueryService 共用这次 UoW 的会话，不要另开连接做同一笔写。
3. **对外只返回 DTO / `OperationResult` / `PageResult`，不返回数据库原始行或领域对象。**
4. **权限先校验，再做数据范围过滤。** 教师只能改自己教学班的成绩，辅导员只能看自己负责的班级，学生只能看本人数据。
5. **写操作留下审计。** 返回的 `OperationResult.audit_id` 用于返回给调用方和审计追溯；不要吞掉审计记录。
6. **涉及重试的写操作使用幂等键。** 保持 `IdempotencyStore` 的 key + 请求指纹语义，不能只比 key 不看请求内容。
7. **核心数据不做硬删除。** 成绩、选课、审计、历史开课等只作状态流转；清理必须在 `RetentionService` 白名单和审计约束内进行。
8. **不要提交运行期数据或口令。** `runtime/`、备份文件、导出文件、日志、真实账号口令都不属于仓库内容。

## 交接完成的最低标准

- [ ] 能在干净环境按 [operations.md](operations.md) 完成 `init-db`、`health`、启动 `academic_http`，并登录拿到会话令牌。
- [ ] 能说明一次写用例从 Facade 到 Repository 的完整路径，以及一次读用例到 QueryService 的路径。
- [ ] 知道 [handover-checklist.md](handover-checklist.md) 中的学期/选课/成绩/CSV/备份限制。
- [ ] 能用临时数据库跑完 [testing.md](testing.md) 的自动化测试和手工主流程。
- [ ] 改方法签名后同步更新 [api-reference.md](../../api-reference.md)、模块文档和测试。
