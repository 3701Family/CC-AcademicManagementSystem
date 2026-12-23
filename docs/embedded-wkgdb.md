# 内嵌 WKGDB 运行说明

项目内嵌了 WKGDB 的 Windows x64 发布包，后端默认自动启动本地 WKGDB 实例，不再要求用户先手工启动数据库服务。

## 内嵌内容

```text
vendor/wkgdb/
  wkgdb-server.exe
  wkgdb-cli.exe
  _internal/
  README.md
  Communication-Protocol-v2.md

academic_wkgdb/
  embedded.py    WKGDB 进程的启动、探测、停止和退出清理
```

后端仍然只通过 WKGDB 的 HTTP `/api/v2` 接口访问数据库；`academic_wkgdb` 只管理进程生命周期，不直接读写数据库文件。

## 启动流程

`create_backend()` 构造完门面后会调用 `EmbeddedWkgDb.ensure_started()`：

1. 如果 `ACADEMIC_AUTO_START_DATABASE=false`，不启动内嵌实例。
2. 如果 `ACADEMIC_DB_URL` 不是 `http://` 本机地址（`127.0.0.1`、`localhost`、`::1`），不启动内嵌实例。
3. 如果本机端口已有健康 WKGDB，直接附着，不重启、不抢占。
4. 否则从 `vendor/wkgdb/wkgdb-server.exe` 启动子进程，等待健康检查通过。
5. 启动失败时抛出 `SERVICE_UNAVAILABLE`，日志写入数据目录同级的 `wkgdb-server.log`。

## 生命周期

- 后端只停止由自己启动的 WKGDB。已有外部实例不会被接管或关闭。
- `backend.close()` 会先关闭 WKGDB 服务会话，再停止由本后端启动的内嵌实例。
- 进程正常退出时，`atexit` 会再次尝试停止已启动的实例。
- 数据保存在 `ACADEMIC_DATABASE_DATA_DIR`；关闭再启动后端不会丢失数据。
- 未设置 `ACADEMIC_AUTO_START_DATABASE=false` 且具备服务账号配置时，`create_backend()`、`python -m academic_backend init-db`、`python -m academic_backend health` 和 `python -m academic_http` 都会按需启动内嵌实例。

## 配置

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `ACADEMIC_AUTO_START_DATABASE` | `true` | 是否自动启动内嵌 WKGDB |
| `ACADEMIC_WKGDB_SERVER_PATH` | `vendor/wkgdb/wkgdb-server.exe` | 内嵌 WKGDB 可执行文件路径 |
| `ACADEMIC_DATABASE_DATA_DIR` | `runtime/wkgdb-data` | 内嵌实例数据目录 |
| `ACADEMIC_WKGDB_STARTUP_TIMEOUT_SECONDS` | `20` | 启动等待上限（秒） |
| `ACADEMIC_DB_URL` | `http://127.0.0.1:12224` | 内嵌实例监听地址；非本机地址会直接作为外部地址使用 |
| `ACADEMIC_DB_USERNAME` / `ACADEMIC_DB_PASSWORD` | 无 | WKGDB 服务账号；内嵌实例首次启动时作为 bootstrap admin |

首次启动空数据目录时，`ACADEMIC_DB_USERNAME` / `ACADEMIC_DB_PASSWORD` 会通过子进程环境变量传给 WKGDB 的 bootstrap admin；不会出现在命令行参数中。已有数据目录不会重复创建管理员。

## 初始化数据库

```powershell
$env:ACADEMIC_DB_USERNAME = "<wkgdb-service-account>"
$env:ACADEMIC_DB_PASSWORD = "<wkgdb-service-password>"
python -m academic_backend init-db `
  --admin-username admin `
  --admin-password "<应用管理员口令>" `
  --admin-full-name "系统管理员"
```

该命令会启动内嵌 WKGDB、执行建表和应用管理员初始化，结束后停止本次启动的实例。
应用管理员和 WKGDB 服务账号是两套账号。

## 冷备与恢复

内嵌管理器公开了 `backend.embedded_database`：

```python
backend.embedded_database.stop()
backend.system.trigger_backup(token, BackupRequest(note="cold backup"))
backend.embedded_database.ensure_started()
```

恢复时同样先 `stop()`，完成后 `ensure_started()`。外部 WKGDB 不受 `stop()` 控制，需要单独停机。

## 连接外部或远程 WKGDB

如果希望由外部服务管理 WKGDB，设置：

```powershell
$env:ACADEMIC_AUTO_START_DATABASE = "false"
$env:ACADEMIC_DB_URL = "http://<host>:<port>"
```

`ACADEMIC_DB_URL` 使用非本机地址时，自动启动逻辑本身就会跳过，即使没有显式关闭自动启动。

## 运行数据

`runtime/` 已被 `.gitignore` 忽略。默认目录布局：

```text
runtime/
  wkgdb-data/          内嵌 WKGDB 数据
  wkgdb-server.log     最近一次内嵌 WKGDB 启动日志
```

`vendor/wkgdb/` 是发布包内容，需要随项目一起提交；不要将 `runtime/` 中的运行时数据提交到仓库。
