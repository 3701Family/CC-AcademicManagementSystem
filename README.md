# CC-AcademicManagementSystem

学业管理系统。当前仓库实现了 Python 后端；前端另行实现。

## 文档

- [文档索引](docs/README.md)
- [HTTP API 与传输协议](docs/http-api.md)
- [Python Facade / HTTP API 参考](docs/api-reference.md)
- [WKGDB HTTP/JSON 通讯协议 v2](docs/Communication-Protocol-v2.md)
- [学业管理系统后端架构](docs/学业管理系统后端架构.txt)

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
```

数据库访问统一经 `WKGDB /api/v2` HTTP/JSON 协议完成，业务代码不直接访问数据库文件。

## 环境要求

- Python 3.10+
- 已启动支持 v2 协议的 WKGDB 服务
- WKGDB 服务账号需要能够创建/读写应用表（通常使用 WKGDB 管理员账号）

## 配置

配置通过 `ACADEMIC_*` 环境变量加载：

| 变量 | 说明 |
| --- | --- |
| `ACADEMIC_DB_URL` | WKGDB 地址，默认 `http://127.0.0.1:12224` |
| `ACADEMIC_DB_USERNAME` / `ACADEMIC_DB_PASSWORD` | WKGDB 服务账号 |
| `ACADEMIC_DB_TIMEOUT_SECONDS` | HTTP 超时，默认 10 |
| `ACADEMIC_DB_MAX_RETRIES` | 健康检查/连接建立的重试次数 |
| `ACADEMIC_SESSION_TTL_SECONDS` | 应用登录会话有效期 |
| `ACADEMIC_PAGE_SIZE` / `ACADEMIC_MAX_PAGE_SIZE` | 默认与最大分页大小 |
| `ACADEMIC_LOG_LEVEL` | 日志级别 |
| `ACADEMIC_DATABASE_DATA_DIR` | WKGDB 数据目录（冷备/恢复使用） |
| `ACADEMIC_BACKUP_DIR` | 冷备输出目录 |
| `ACADEMIC_EXPORT_DIR` | 报表 CSV 导出目录 |
| `ACADEMIC_BOOTSTRAP_ADMIN` / `ACADEMIC_BOOTSTRAP_ADMIN_PASSWORD` | 首个应用管理员账号（仅初始化时使用） |

口令只保存在内存或哈希中，不写入日志、响应或审计明细。

## 初始化数据库

先在 WKGDB 侧启动服务并准备服务账号，再执行：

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

健康检查：

```powershell
python -m academic_backend health
```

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
- `admin`：基础数据、学期/开课/排课、人员与权限、申请审核、审计、报表
- `counselor`：负责班级、班级学生、班级成绩统计、预警、奖学金候选、班级报表
- `reporting`：选课报表、课程饱和度、教师上课/授课统计、教室占用、前 N 课程、报表导出
- `system`：配置、阈值、健康/恢复状态、冷备/校验/恢复、清理、导出任务

所有写用例在应用服务层开启事务并记录审计；写操作返回 `OperationResult`，其中包含审计编号。
选课、退课、成绩修改/审核等关键写操作支持幂等键，重复请求不会重复执行。

## 独立 HTTP 网关

`academic_http` 是独立于后端的传输模块，只调用公开 Facade、DTO 和错误模型，不修改业务代码。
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

## 冷备与恢复

冷备要求 WKGDB 已停止，且后端进程仍持有未过期的管理员登录会话：

```python
backend.system.trigger_backup(token, BackupRequest(note="cold backup"))
```

恢复前同样必须停止 WKGDB，并显式确认：

```python
backend.system.restore_backup(
    token, RestoreRequest(backup_path="<备份目录>", confirm=True)
)
```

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

WKGDB 集成测试需要额外设置：

```powershell
$env:ACADEMIC_RUN_INTEGRATION = "1"
$env:ACADEMIC_DB_USERNAME = "<wkgdb-service-account>"
$env:ACADEMIC_DB_PASSWORD = "<wkgdb-service-password>"
```

集成测试会向数据库写入测试数据，请使用可丢弃的测试数据库。
