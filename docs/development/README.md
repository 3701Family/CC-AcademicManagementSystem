# 开发交接总览（后端 + 前端）

> 交接范围：整个仓库。后端资料覆盖 `academic_backend/`、`academic_http/`、`academic_wkgdb/`、`vendor/wkgdb/`；前端资料覆盖 `frontend/` 的全部原生 ES Modules 前端代码，以及 `desktop/` 中与前端配合的静态服务器、pywebview 桥接、配置注入和窗口壳。
> 两套资料独立维护：后端文档围绕 Python 模块化单体；前端文档聚焦前端架构、页面/模块、路由权限与桌面壳交接。
>
> 文档基线：`develop` 分支的 2026-12-24 快照（父提交 `2367e47`）。后端 Python 包版本 `0.1.0`，数据库 `schema_version = 1`。
> 如果本文的数字、方法名与代码不一致，以当前代码、自动生成的 [API 参考](../api-reference.md) 和测试为准。

## 交接文档地图

| 范围 | 文档 | 回答什么问题 |
| --- | --- | --- |
| 前端 / 桌面 | [frontend-overview.md](frontend-overview.md) | 前端交接总览：分层、目录、阅读顺序、运行方式、接手必读 |
| 前端 / 桌面 | [frontend-architecture.md](frontend-architecture.md) | 启动链路、路由/守卫/页面栈、API/缓存/幂等、事件、弹层、桌面桥接、图表与样式 |
| 前端 / 桌面 | [frontend-modules.md](frontend-modules.md) | 入口、core、组件、图表、62 个页面/工具模块与桌面配合模块的职责和 API |
| 前端 / 桌面 | [frontend-route-map.md](frontend-route-map.md) | 64 条路由的路径、layout、组件与前端守卫条件 |
| 前端 / 桌面 | [frontend-work-guide.md](frontend-work-guide.md) | 运行/调试、加页面/报表/API 示例、测试现状、已知限制与验收检查单 |
| 后端 | [architecture.md](architecture.md) | 分层与依赖方向、启动/读写路径、事务、权限、审计；新增功能放哪层 |
| 后端 | [modules.md](modules.md) | 每个包/服务/基础设施类的职责、关键文件和关键方法 |
| 后端 | [data-model-and-rules.md](data-model-and-rules.md) | 数据表分组、唯一约束、状态机、选课/成绩/绩点/阈值规则 |
| 后端 | [operations.md](operations.md) | 初始化、启动、配置、CSV、排障、冷备恢复、数据与日志位置 |
| 后端 | [testing.md](testing.md) | 测试怎么跑、如何隔离真实 WKGDB、手工验收 |
| 后端 | [handover-checklist.md](handover-checklist.md) | 接手必知的坑、当前限制、易改坏处、建议后续改进 |

**前端/桌面接手人**：先读 [frontend-overview.md](frontend-overview.md)，再按其中“推荐接手顺序”阅读前后端边界、桌面配置注入关系和验收指南。
**后端接手人**：从下面“后端交接：先读这一页”开始。

---

## 后端交接：先读这一页

这是一个 **Python 模块化单体**，不是微服务：

```text
前端 / 桌面壳 / HTTP 客户端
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
- **对前端**：只暴露 `auth / student / teacher / admin / counselor / reporting / system` 七个 Facade、DTO 和统一错误模型；业务规则不能下放到前端。
- **对数据库**：只用 `WkgDbClient` 访问 WKGDB 的 HTTP/JSON 接口，不直接打开数据库文件。WKGDB 的启动参数和二进制属于运行时，不要在业务代码里硬编码。
- **长期数据**：核心学业、历史、审计记录不做硬删除；清理服务只处理白名单中的过程/临时数据。
- **独立网关**：`academic_http/` 把 Facade 自动映射成 HTTP JSON 路由，不修改后端业务代码，也不绕过 Facade 直连数据库。

## 数量速查

| 项目 | 当前值 |
| --- | ---: |
| 数据库表 | 36（含 `schema_meta`） |
| 对外 Facade | 7 |
| 对外公开方法 | 128 |
| AdminFacade 方法 | 79（身份 21、组织 21、教学 23、成绩审批 4、报表 7、CSV 3） |
| 后端测试方法 | 88 |
| HTTP 网关测试方法 | 32 |
| 后端运行期第三方 Python 依赖 | 0（标准库 + 内嵌 WKGDB 可执行文件） |

Facade 方法数来自当前 `academic_backend/interfaces/facade/*.py`；测试数为 `test_*.py` 中 `def test_` 的静态统计。完整方法签名、返回 DTO 和参数名以 [api-reference.md](../api-reference.md) 为准。

## 已实现的后端能力

- **身份与权限**：人员—账号分离；账号启用/停用；角色与权限；注册申请、角色申请审批；登录、登出、改密；会话内存存储；RBAC 授权；管理操作审计。
- **组织与人员**：学院、专业、班级、教师、辅导员、学生、班级归属变更、辅导员负责班级。当前归属/负责有历史和唯一性约束。
- **教学资源**：课程、先修关系、学期、教室、开课教学班、主讲及聘任教师、排课（教室与教师时间冲突检查）、学期状态与当前学期。
- **学业过程**：选课/退课（容量、先修、时间窗口、学籍状态、幂等）；成绩录入、提交、锁定、发布；已锁定/已发布成绩的修改申请与审批；课程评价；成绩加权、绩点、及格与统计口径。
- **查询与报表**：学生/教师课表、班级学生与归属、选课报表、课程饱和度、教师授课与工作量、教室占用、Top N、成绩分段、学业预警、奖学金候选、班级报表、报表导出。
- **系统运维**：健康与恢复状态、配置字典、规则阈值、导出任务、冷备/校验/恢复、受控清理与清理批次。
- **数据交换**：15 个管理员基础数据集的 CSV 导出、模板、导入（逐行错误、自然键判重、幂等/部分成功语义）；有 Python Facade、HTTP JSON 与 HTTP 文件上传/下载三条入口。
- **运行方式**：Windows x64 内嵌 WKGDB 自动启动/停止与数据保留；可切换外部/远程 WKGDB；独立 `python -m academic_http` 网关；`python -m academic_backend init-db / health / info` 入口。

## 后端交接文档地图

| 文档 | 回答什么问题 |
| --- | --- |
| [architecture.md](architecture.md) | 分层与依赖方向是什么？启动、读路径、写路径、事务、权限、审计如何串起来？新增功能该放哪一层？ |
| [modules.md](modules.md) | 每个包/服务/基础设施类的职责、关键文件和关键方法是什么？哪段代码在做什么？ |
| [data-model-and-rules.md](data-model-and-rules.md) | 36 张表如何分组？重要唯一约束、状态机、选课/成绩/绩点/阈值规则是什么？ |
| [operations.md](operations.md) | 如何初始化、启动、配置、导入 CSV、日常排障、冷备恢复？数据与日志在哪里？ |
| [testing.md](testing.md) | 测试怎么跑？哪些要真实 WKGDB？哪些路径已验证？手工验收怎么做？ |
| [handover-checklist.md](handover-checklist.md) | 接手时必须知道的坑、当前限制、容易改坏的地方、建议的后续改进是什么？ |

## 后端推荐阅读顺序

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
    student/                 选课、退课、成绩、评价、课表、归属
    teacher/                 本人教学班、名单、成绩、修改申请、统计
    counselor/               本人负责班级、班级学生、预警、奖学金候选、报表
    reporting/               校级报表与阈值提供器
    system/                  健康、配置、阈值、清理、备份恢复
  infrastructure/
    db_adapter/              WKGDB HTTP 客户端、错误翻译、schema、SchemaManager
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
docs/development/            本交接手册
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
| 全部 Facade / HTTP 方法签名 | [docs/api-reference.md](../api-reference.md) |
| HTTP 网关传输协议、令牌、信封、CSV 文件接口 | [docs/http-api.md](../http-api.md) / [academic_http/README.md](../../academic_http/README.md) |
| CSV 数据集、列、导入顺序、模式和审计 | [docs/csv-import-export.md](../csv-import-export.md) |
| CSV 模板逐列填写指南 | [docs/csv-template-guide.md](../csv-template-guide.md) |
| 内嵌 WKGDB 的运行、配置、冷备与外部数据库 | [docs/embedded-wkgdb.md](../embedded-wkgdb.md) |
| WKGDB HTTP/JSON 通讯协议 | [docs/Communication-Protocol-v2.md](../Communication-Protocol-v2.md) |
| 原始后端架构设计稿 | [docs/学业管理系统后端架构.txt](../学业管理系统后端架构.txt) |

本目录是**交接视角的总览与索引**：把架构、模块、数据规则、运行和验证串成一份可执行的工作说明；上面的规范文档在细节上优先。若后续改动了 Facade 签名、数据表或运行配置，请同步更新本目录和对应规范文档。

## 改后端前必须遵守的八条纪律

1. **业务规则放 domain，用例编排放 application，基础设施只做技术实现。** 不要把权限、状态机或成绩计算写进 HTTP 层、前端或 SQL 拼装代码。
2. **写操作必须有事务边界。** 使用 `with self._uow.write() as uow:`；Repository 和 QueryService 共用这次 UoW 的会话，不要另开连接做同一笔写。
3. **对外只返回 DTO / `OperationResult` / `PageResult`，不返回数据库原始行或领域对象。**
4. **权限先校验，再做数据范围过滤。** 教师只能改自己教学班的成绩，辅导员只能看自己负责的班级，学生只能看本人数据。
5. **写操作留下审计。** 返回的 `OperationResult.audit_id` 用于前端提示和审计追溯；不要吞掉审计记录。
6. **涉及重试的写操作使用幂等键。** 保持 `IdempotencyStore` 的 key + 请求指纹语义，不能只比 key 不看请求内容。
7. **核心数据不做硬删除。** 成绩、选课、审计、历史开课等只作状态流转；清理必须在 `RetentionService` 白名单和审计约束内进行。
8. **不要提交运行期数据或口令。** `runtime/`、桌面应用数据目录、备份文件、导出文件、日志、真实账号口令都不属于仓库内容。

## 后端交接完成的最低标准

- [ ] 能在干净环境按 [operations.md](operations.md) 完成 `init-db`、`health`、启动 `academic_http`，并登录拿到会话令牌。
- [ ] 能说明一次写用例从 Facade 到 Repository 的完整路径，以及一次读用例到 QueryService 的路径。
- [ ] 知道 [handover-checklist.md](handover-checklist.md) 中的学期/选课/成绩/CSV/备份限制。
- [ ] 能用临时数据库跑完 [testing.md](testing.md) 的自动化测试和手工主流程。
- [ ] 改方法签名后同步更新 [api-reference.md](../api-reference.md)、模块文档和测试。
