# CC-AcademicManagementSystem

本项目作为**某大学数据库课程设计作业**的一部分，使用 `MIT 许可证` 进行开源，允许任何人使用、讨论、交流学习。

因为作业期限本身很短，故本项目使用 Deepseek Harness 进行辅助开发。

学业管理系统。仓库同时包含原生 HTML/CSS/ES Modules 前端、Python 后端、内嵌 WKGDB，以及基于 pywebview + PyInstaller 的 Windows 桌面发布方案。可以运行前后端合一的桌面程序，也可以分别运行前端桌面壳与独立后端服务。

## 文档

- [文档索引](docs/README.md)
- [内嵌 WKGDB 运行说明](docs/embedded-wkgdb.md)
- [HTTP API 与传输协议](docs/http-api.md)
- [CSV 批量导入导出](docs/csv-import-export.md)
- [CSV 模板填写指南](docs/csv-template-guide.md)：15 个模板每列的含义、合法值、默认值、自然键、引用关系与可照抄示例。
- [后端开发交接手册](docs/development/backend/README.md)：仅覆盖后端，包含架构、模块、数据规则、运行运维、测试验收与交接检查清单。
- [前端开发交接总览](docs/development/frontend/README.md)：仅覆盖前端与桌面壳，包含架构、模块清单、路由权限、维护验收。
- [Python Facade / HTTP API 参考](docs/api-reference.md)
- [WKGDB HTTP/JSON 通讯协议 v2](docs/Communication-Protocol-v2.md)
- [学业管理系统后端架构](docs/学业管理系统后端架构.txt)

## 前端

前端位于 `frontend/`，不依赖 npm 构建，直接使用原生 ES Modules、HTML 与 CSS：

- `frontend/index.html`：页面入口；`frontend/js/config.js`：浏览器开发时的运行时配置。
- `frontend/js/core/`：路由、页面栈、权限守卫、API 客户端、幂等、缓存、事件、格式化、桌面桥接等。
- `frontend/js/pages/`：登录/注册/首次初始化、工作台、学生、教师、辅导员、管理员、报表中心与系统运维页面。
- `frontend/js/pages/reporting/`：选课、饱和度、教师授课、教师工作量、教室占用、Top N 课程与导出任务。
- `frontend/js/pages/system/`：系统状态、配置、阈值、冷备/校验/恢复、数据清理与清理批次。
- `frontend/js/pages/admin/csv-transfer.js`：15 个管理员基础数据集的 CSV 导出、模板下载、单文件上传/粘贴导入，以及 ZIP 批量导入与逐文件结果。
- `frontend/js/components/searchable-select.js`：院系、专业、班级、课程、教学班、教师/人员、教室、学期、权限等实体统一使用搜索式下拉（单选/多选），不再用原生下拉或平铺多选框选择大量实体。
- `frontend/js/charts/` 与 `frontend/assets/vendor/echarts/`：本地 ECharts 适配、图表注册与离线资源。

浏览器开发预览（将 `frontend/js/config.js` 中的 `apiBaseUrl` 指向已启动的后端）：

```powershell
python -m http.server 19090 --bind 127.0.0.1 --directory frontend
```

浏览器模式使用 Blob 下载 CSV；桌面模式通过 pywebview 原生保存对话框写出客户端生成的 CSV。报表导出由后端生成 CSV 与导出任务记录。管理员可在“管理中心 → 数据交换 → CSV 导入导出”导出数据集、下载空白模板、上传或粘贴 CSV 导入，并查看带 CSV 行号的逐行错误。详细规则见 [docs/csv-import-export.md](docs/csv-import-export.md)。

## 桌面版与独立分发

构建依赖见根目录 `requirements.txt`（Windows x64、Python 3.14 测试通过：pywebview 6.2.1、pythonnet 3.2.1、PyInstaller 6.22.3）。安装依赖后在仓库根目录执行：

```powershell
python -m scripts.build_desktop
```

脚本在 `build/` 下生成三个独立的 onedir 发布目录（**分发时必须复制整个目录，exe 与 `_internal` 不能分开**；`build/` 与 `*.spec` 已被 `.gitignore` 忽略）：

| 发布目录 | 入口 | 包含内容 | 用途 |
| --- | --- | --- | --- |
| `build/AcademicManagementSystem/` | `AcademicManagementSystem.exe` | pywebview + 前端资源 + HTTP 网关 + 内嵌 WKGDB | 单机一体化，开箱即用 |
| `build/AcademicFrontend/` | `AcademicFrontend.exe` | pywebview + 前端资源；**不含后端与 WKGDB** | 独立前端，连接远程/独立后端 |
| `build/AcademicBackend/` | `AcademicBackend.exe` | HTTP 网关 + 后端 + 内嵌 WKGDB（`wkgdb-server.exe` 与 `_internal`） | 独立后端服务，可用独立前端或任意 HTTP 客户端连接 |

采用 onedir 而不是 onefile：启动无需把程序自解压到系统临时目录，避免部分受限环境下 `Could not create temporary directory!` 或 pythonnet 的 .NET 程序集从受限路径加载失败。每个桌面程序同时包含 `_internal/vendor/wkgdb-bundle.zip`（前端独立版除外）；首次启动时把其中完整的 `wkgdb-server.exe` + `_internal` 原样解压到用户数据目录的 `wkgdb-runtime/`，之后由内嵌 WKGDB 生命周期管理器启动、停止和备份。

如果默认的用户数据目录不可写（例如受限的 `Administrator` 配置文件导致 `%LOCALAPPDATA%\AcademicManagementSystem` 无法创建），桌面程序会自动探测并回退到可写位置：exe 同目录的 `data\`、临时目录、公共文档等。实际使用的数据目录会写入运行日志的 `application data directory` 行，错误弹窗也会显示真实日志路径；回退到 exe 同目录的 `data\` 时，请保留该文件夹以保存配置和数据库。

对于 pythonnet 的 .NET Framework 程序集加载，桌面程序首次运行还会用探针进程确认实际可加载的位置；如果 exe 同目录的回退目录被系统策略拒绝，会自动尝试 `%PUBLIC%\Documents\AcademicManagementSystem`、`%TEMP%`、`%PROGRAMDATA%` 等位置。探测成功的运行时会缓存，后续启动直接使用。遇到启动失败时，`logs\desktop.log` 或错误弹窗会显示已尝试的位置。

> **Windows 完整性标签提醒**：如果程序位于 DSH 等工作区目录内（例如 `D:\database\...`），该目录会继承 Windows 的 Low 完整性标签。此时即使文件权限正常，.NET Framework 也会把其中的 `Python.Runtime.dll` 识别为 Internet 来源并拒绝加载，报 `Failed to resolve Python.Runtime.Loader.Initialize`（底层为 `0x80131515` / `NotSupportedException`）。这不是数据目录权限问题，也不要只改目录 ACL：请把发布 zip 解压到工作区之外的普通目录（例如 `D:\AcademicManagementSystem-v1.0.2`）再运行。可用 `[System.Security.Policy.Zone]::CreateFromUrl('file:///D:/.../Python.Runtime.dll').SecurityZone` 核对，结果为 `Internet` 就属于此情况，复制到普通目录后应为 `MyComputer`。

### 一体化桌面版（推荐给单机用户）

1. 双击 `build/AcademicManagementSystem/AcademicManagementSystem.exe`（需要 Windows 10/11 自带的 Microsoft Edge WebView2 Runtime）。
2. 首次启动进入初始化页，创建系统管理员账号；初始化完成后登录使用。
3. 应用自动选择本机回环端口启动 HTTP 网关与内嵌 WKGDB，并加载本地静态前端。
4. 默认数据位于 `%LOCALAPPDATA%\AcademicManagementSystem\`：`config.json`、`wkgdb-data/`、`backups/`、`exports/`、`logs/desktop.log`。

一体化桌面版使用 pywebview 原生能力：持久化主题/密度、窗口尺寸与位置；首次初始化管理员；客户端 CSV 通过原生保存对话框写出；导出完成后可在资源管理器中定位文件；在“系统运维 → 备份管理”可通过 pywebview 桥停止/启动内嵌 WKGDB，执行冷备、校验与恢复，并在维护模式下继续使用已认证会话。

### 独立前端

1. 先启动独立后端（见下节）或连接已有后端。默认后端地址为 `http://127.0.0.1:8080`。
2. 双击 `build/AcademicFrontend/AcademicFrontend.exe`。若后端未启动，页面会显示“服务暂不可用”，点击 **设置后端地址** 填入后端根地址（例如 `http://192.168.1.20:8080`），保存后应用自动重新加载。
3. 也可以用命令行 `AcademicFrontend.exe --api-url http://192.168.1.20:8080`，或首次运行前设置环境变量 `ACADEMIC_API_URL`。已保存的地址位于 `%LOCALAPPDATA%\AcademicFrontend\config.json`，也可在上面的服务页随时修改。

独立前端没有任何后端模块或 WKGDB，仅负责 pywebview 窗口、本地 UI 资源、原生保存与后端地址配置。

### 独立后端

`AcademicBackend.exe` 是带控制台的独立服务程序，内置后端、HTTP 网关与可执行 WKGDB（含完整 `_internal`）：

```powershell
# 默认监听 127.0.0.1:8080
.\build\AcademicBackend\AcademicBackend.exe

# 自定义监听地址/端口与首次管理员（可选）
.\build\AcademicBackend\AcademicBackend.exe --host 0.0.0.0 --port 8080 `
  --admin-username admin --admin-password "Admin@123456"
```

- 默认数据位于 `%LOCALAPPDATA%\AcademicBackend\`（配置、WKGDB 数据、导出与备份目录、日志）。
- 不传管理员参数时，首次启动自动生成 `admin` 的强随机密码，打印到控制台并写入 `%LOCALAPPDATA%\AcademicBackend\ADMIN_FIRST_LOGIN.txt`；登录后请修改密码并删除该文件。
- 后端启动后显示网关地址、`/health`、`/api/routes`、数据/导出/备份目录；按 Ctrl+C 会先关闭 HTTP 网关、再停止 WKGDB 后退出。
- 可通过环境变量 `ACADEMIC_BOOTSTRAP_ADMIN` / `ACADEMIC_BOOTSTRAP_ADMIN_PASSWORD` 提供首次管理员，与 README 后文的原生后端环境变量一致。
- CORS 允许任意回环端口的前端桌面壳连接，因此独立前端默认可以直接连接独立后端。

### 本地源码运行与构建说明

```powershell
python -m desktop.main          # 源码运行一体化桌面版
python -m desktop.backend_main --port 8080
python -m desktop.frontend_main --api-url http://127.0.0.1:8080
```

设置 `ACADEMIC_APP_DATA_DIR` 可把桌面程序的配置/数据重定向到测试目录。若 Windows 策略或 ACL 阻止 .NET 从发布目录加载 pythonnet / WebView2 程序集，程序会把这两个小型运行时自动复制到 `%LOCALAPPDATA%\AcademicManagementSystem\runtime\` 后加载；也支持 `ACADEMIC_PYTHONNET_RUNTIME_DIR`、`ACADEMIC_WEBVIEW_RUNTIME_DIR` 指定已经就绪的同结构目录（主要用于受限环境或自动化测试）。

## 后端概览

后端按《学业管理系统后端架构》组织为模块化单体：

```text
academic_backend/
  domain/          纯领域实体与规则（不依赖数据库/HTTP）
  application/     用例编排、事务边界、权限与审计
  infrastructure/  WKGDB HTTP 适配器、Repository、UnitOfWork、查询服务、RBAC、审计、备份、清理、导出
  interfaces/      Facade、DTO、统一错误模型
  config/          环境配置、字典、规则阈值
  tests/           领域单测与 WKGDB 集成测试
academic_wkgdb/    内嵌 WKGDB 进程生命周期管理
academic_http/     独立 HTTP 网关
vendor/wkgdb/      内嵌 WKGDB Windows x64 发布包
```

数据库访问统一经 `WKGDB /api/v2` HTTP/JSON 协议完成，业务代码不直接访问数据库文件。
项目内嵌 WKGDB 发布包，后端默认自动拉起本地服务并管理其生命周期。

## 环境要求

- Python 3.10+
- Windows x64（内嵌 WKGDB 发布包为 Windows x64；也可配置为连接外部/远程 WKGDB）
- 无需手动启动 WKGDB：后端默认会使用 `vendor/wkgdb/wkgdb-server.exe`
- WKGDB 服务账号需要能够创建/读写应用表（通常使用 WKGDB 管理员账号）；该账号同时用于内嵌实例首次启动的 bootstrap admin

## 配置

配置通过 `ACADEMIC_*` 环境变量加载：

| 变量 | 说明 |
| --- | --- |
| `ACADEMIC_DB_URL` | WKGDB 地址，默认 `http://127.0.0.1:12224` |
| `ACADEMIC_DB_USERNAME` / `ACADEMIC_DB_PASSWORD` | WKGDB 服务账号；内嵌实例首次启动时作为 bootstrap admin |
| `ACADEMIC_DB_TIMEOUT_SECONDS` | HTTP 超时，默认 10 |
| `ACADEMIC_DB_MAX_RETRIES` | 健康检查/连接建立的重试次数 |
| `ACADEMIC_AUTO_START_DATABASE` | 是否自动启动内嵌 WKGDB，默认 `true` |
| `ACADEMIC_WKGDB_SERVER_PATH` | 内嵌 WKGDB 可执行文件，默认 `vendor/wkgdb/wkgdb-server.exe` |
| `ACADEMIC_WKGDB_STARTUP_TIMEOUT_SECONDS` | 内嵌 WKGDB 启动等待上限，默认 20 |
| `ACADEMIC_SESSION_TTL_SECONDS` | 应用登录会话有效期 |
| `ACADEMIC_PAGE_SIZE` / `ACADEMIC_MAX_PAGE_SIZE` | 默认与最大分页大小 |
| `ACADEMIC_LOG_LEVEL` | 日志级别 |
| `ACADEMIC_DATABASE_DATA_DIR` | WKGDB 数据目录；自动启动时默认 `runtime/wkgdb-data`，冷备/恢复使用 |
| `ACADEMIC_BACKUP_DIR` | 冷备输出目录 |
| `ACADEMIC_EXPORT_DIR` | 报表 CSV 导出目录 |
| `ACADEMIC_BOOTSTRAP_ADMIN` / `ACADEMIC_BOOTSTRAP_ADMIN_PASSWORD` | 首个应用管理员账号（仅初始化时使用） |

口令只保存在内存或哈希中，不写入日志、响应或审计明细。

## 初始化数据库

无需手动启动 WKGDB。设置服务账号后执行，后端会自动拉起内嵌 WKGDB：

```powershell
$env:ACADEMIC_DB_USERNAME = "<wkgdb-service-account>"
$env:ACADEMIC_DB_PASSWORD = "<wkgdb-service-password>"
python -m academic_backend init-db `
  --admin-username admin `
  --admin-password "<应用管理员口令>" `
  --admin-full-name "系统管理员"
```

该命令会创建业务表、索引、内置权限/角色和管理员账号。可重复执行，不会覆盖已有业务数据。
应用管理员与 WKGDB 服务账号是两套账号：前者用于登录本后端的 Facade，后者仅用于后端访问 WKGDB。
`init-db` 结束时会停止本次由后端启动的内嵌 WKGDB；数据保存在数据目录中。

健康检查：

```powershell
python -m academic_backend health
```

`health` 在配置了服务账号时会按需启动内嵌 WKGDB，检查完成后停止该次启动的实例。

## 内嵌 WKGDB

- 发布包位于 `vendor/wkgdb/`，包含 `wkgdb-server.exe`、`_internal/` 和协议文档。
- `ACADEMIC_DB_URL` 指向本机（`127.0.0.1`/`localhost`/`::1`）且无法连接时，`create_backend()` 会启动内嵌实例。
- 如果本机已有 WKGDB 在运行，后端只连接该实例，不会抢占、重启或关闭它。
- 由后端启动的实例在 `backend.close()` 时自动停止；未调用 `close()` 时由进程退出清理。
- 默认数据目录为 `runtime/wkgdb-data`，启动日志为 `runtime/wkgdb-server.log`。
- 设置 `ACADEMIC_AUTO_START_DATABASE=false` 可关闭自动启动，用于连接外部或远程 WKGDB。
- 内嵌实例的首次启动会把 `ACADEMIC_DB_USERNAME` / `ACADEMIC_DB_PASSWORD` 作为 WKGDB bootstrap admin 传入。

详细说明见 [docs/embedded-wkgdb.md](docs/embedded-wkgdb.md)。

## 使用方式

后端对外提供纯 Python Facade 和 DTO：

```python
from academic_backend import create_backend
from academic_backend.interfaces.dto.identity import LoginRequest
from academic_backend.interfaces.dto.organization import CreateCollegeRequest

backend = create_backend()
login = backend.auth.login(
    LoginRequest(username="admin", password="<应用管理员口令>")
)
token = login.session_token

# 通过分门面调用用例
backend.admin.create_college(
    token, CreateCollegeRequest(college_code="CS", college_name="计算机学院")
)
backend.admin.list_roles(token)
backend.student.profile(token)
backend.close()
```

主要门面：

- `auth`：登录、登出、当前用户、修改口令、注册申请、角色申请
- `student`：可选课程、已选课程、选退课、成绩、评价、课表、个人信息
- `teacher`：授课教学班、学生名单、成绩录入/提交、成绩修改申请、课表、成绩统计
- `admin`：基础数据、学期/开课/排课、人员与权限、申请审核、审计、报表、CSV 批量导入导出
- `counselor`：负责班级、班级学生、班级成绩统计、预警、奖学金候选、班级报表
- `reporting`：选课报表、课程饱和度、教师上课/授课统计、教室占用、前 N 课程、报表导出
- `system`：配置、阈值、健康/恢复状态、冷备/校验/恢复、清理、导出任务

所有写用例在应用服务层开启事务并记录审计；写操作返回 `OperationResult`，其中包含审计编号。
选课、退课、成绩修改/审核等关键写操作支持幂等键，重复请求不会重复执行。

## 独立 HTTP 网关

`academic_http` 是独立于后端的传输模块，只调用公开 Facade、DTO 和错误模型，不修改业务代码。
启动网关时会经由 `create_backend()` 自动启动内嵌 WKGDB；若已有 WKGDB 在运行则直接连接。
完整协议见 [docs/http-api.md](docs/http-api.md)，全部接口签名见 [docs/api-reference.md](docs/api-reference.md)。

```powershell
$env:PYTHONPATH = (Get-Location).Path
python -m academic_http --host 127.0.0.1 --port 8080
```

约定：

- 所有 Facade 方法映射为 `POST /api/{facade}/{method}`，例如 `/api/admin/create_college`。
- `GET /health` 返回后端和 WKGDB 健康状态；`GET /api/routes` 返回可用方法及其参数。
- 登录后把 `session_token` 放进 `Authorization: Bearer <token>` 请求头。
- 请求体按目标 DTO 的类型注解自动解码，成功响应为 `{"ok": true, "data": ...}`，错误响应为 `{"ok": false, "error": ...}`。
- 单 DTO 参数可直接传 DTO 字段，也可显式使用 `{"request": {...}}`。

## CSV 批量导入导出

管理员可通过 Python 门面和 HTTP 接口批量导入/导出 15 个基础数据集：学院、专业、班级、人员、账号、辅导员、教师、学生、课程、先修关系、学期、教室、教学班、教学班教师和排课。既可以逐个数据集导入，也可以把多个 CSV 表放进一个 ZIP 压缩包，调用 `admin.import_csv_archive` 或 `POST /api/csv/import-archive` 按依赖顺序逐文件解析导入。接口与列定义见 [docs/csv-import-export.md](docs/csv-import-export.md)；**不知道模板每列怎么填，请看 [CSV 模板填写指南](docs/csv-template-guide.md)**（逐列说明、默认值、枚举、引用关系、15 个可直接照抄的完整示例）。

前端入口：管理员登录后打开“管理中心 → 数据交换 → CSV 导入导出”。页面支持完整数据导出、空白模板下载、CSV 文件上传导入、粘贴文本导入、`skip_existing` / `fail_existing` 重复处理和逐行错误表格；另在页面上方提供“ZIP 批量导入”卡片（选择包含多个 `<dataset>.csv` 的 ZIP，一次提交并展示逐文件结果与忽略文件）。单文件上传走 `POST /api/csv/import/{dataset}`，ZIP 走 `POST /api/csv/import-archive`，完整导出走 `admin.export_csv`，模板下载走 `GET /api/csv/export/{dataset}?template=1`，粘贴导入走 `admin.import_csv`。

Python 门面：

```python
from academic_backend.interfaces.dto.data_transfer import (
    CsvArchiveImportRequest,
    CsvExportRequest,
    CsvImportRequest,
)

backend.admin.list_csv_datasets(token)
backend.admin.export_csv(token, CsvExportRequest(dataset="students"))
backend.admin.import_csv(token, CsvImportRequest(dataset="colleges", content=csv_text))
backend.admin.import_csv_archive(token, CsvArchiveImportRequest(archive=zip_bytes))
```

HTTP 文件接口：

```text
GET  /api/csv/datasets
GET  /api/csv/export/{dataset}              # ?template=1 只导出表头
POST /api/csv/import/{dataset}?mode=skip_existing
POST /api/csv/import-archive?mode=skip_existing   # Content-Type: application/zip
```

CSV 上传使用 `Content-Type: text/csv`，导出文件带 UTF-8 BOM。导入逐行处理，行错误不会回滚之前已成功的行；重复数据默认 `skip_existing`，也可用 `fail_existing` 记为错误。账号导出不包含口令。

## 冷备与恢复

冷备要求 WKGDB 已停止，且后端进程仍持有未过期的管理员登录会话。
如果 WKGDB 是由本后端启动的内嵌实例，可先停止它，备份或恢复后再启动：

```python
backend.embedded_database.stop()
backend.system.trigger_backup(token, BackupRequest(note="cold backup"))
backend.embedded_database.ensure_started()
```

恢复前同样必须停止 WKGDB，并显式确认：

```python
backend.embedded_database.stop()
backend.system.restore_backup(
    token, RestoreRequest(backup_path="<备份目录>", confirm=True)
)
backend.embedded_database.ensure_started()
```

如果 WKGDB 是外部实例，`stop()` 不会停止它，需要由运维单独停机。
备份写入 `ACADEMIC_BACKUP_DIR`，每个备份目录含 `manifest.json` 与 `data/`，恢复前会校验文件哈希。
恢复会保留原数据目录为 `*.pre-restore-*`，便于回退。没有 WKGDB 停机保障时不会执行冷备或恢复。

## 清理

清理只允许白名单内的过程/临时数据表（幂等记录、导出任务、被驳回或过期的注册/角色申请），
核心学业、历史和审计数据不会被清理。支持干跑、留存期、原因和批次记录。

## 测试

```powershell
$env:PYTHONPATH = (Get-Location).Path
python -m unittest discover -s academic_backend/tests -p "test_*.py" -v
python -m unittest discover -s academic_http/tests -p "test_*.py" -v
```

`academic_backend/tests/integration/test_embedded_database.py` 会在 Windows 上使用 `vendor/wkgdb` 启动临时内嵌 WKGDB，验证自动启动、建表和自动停止，不依赖外部数据库服务。
`academic_backend/tests/integration/test_csv_transfer.py` 需要外部 WKGDB 集成环境，验证 15 个数据集的导入、导出、模板、重复模式和权限。
`academic_backend/tests/integration/test_csv_archive.py` 验证 15 个数据集打包为 ZIP 后的逆序条目、依赖排序、逐文件结果、重复模式与坏文件继续；解析层单测在 `academic_backend/tests/test_csv_archive.py`。

其余 WKGDB 集成测试需要额外设置：

```powershell
$env:ACADEMIC_RUN_INTEGRATION = "1"
$env:ACADEMIC_DB_USERNAME = "<wkgdb-service-account>"
$env:ACADEMIC_DB_PASSWORD = "<wkgdb-service-password>"
```

集成测试会向数据库写入测试数据，请使用可丢弃的测试数据库。
