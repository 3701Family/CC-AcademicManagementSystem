# academic_http

独立 HTTP 网关模块，只通过 `academic_backend` 的公开 Facade、DTO 和错误模型工作。
它不修改后端业务代码，也不直接访问 WKGDB 或数据库文件。

所有 Facade 方法清单与参数签名见 [../docs/api-reference.md](../docs/api-reference.md)。

## 启动

首次使用先按后端 README 执行 `python -m academic_backend init-db` 建表；之后配置 `ACADEMIC_*` 环境变量并启动。
启动网关时，后端会自动拉起内嵌 WKGDB；如果本机已有 WKGDB 在运行则直接连接。

```powershell
$env:PYTHONPATH = (Get-Location).Path
python -m academic_http --host 127.0.0.1 --port 8080
```

可选参数：

- `--host`：监听地址，默认 `127.0.0.1`
- `--port`：监听端口，默认 `8080`
- `--max-body-bytes`：请求体上限，默认 `1048576`

## 路由

所有 Facade 方法统一映射为：

```text
POST /api/{facade}/{method}
```

`facade` 为：

```text
auth | student | teacher | admin | counselor | reporting | system
```

另有辅助接口：

| 方法与路径 | 说明 |
| --- | --- |
| `GET /health` | 返回后端 WKGDB 健康、恢复状态、限额和 capabilities |
| `GET /api/routes` | 返回所有 Facade 方法、是否需要令牌、参数名称和参数类型 |

`GET /api/routes` 适合前端自动生成调用代码或做调试。

### CSV 文件接口

保留通用 JSON 路由的同时，网关还提供直接下载/上传 CSV 文件的接口：

| 方法与路径 | 说明 |
| --- | --- |
| `GET /api/csv/datasets` | 返回可用数据集、列和必填列 |
| `GET /api/csv/export/{dataset}` | 返回 `text/csv` 文件；`?template=1` 只返回表头 |
| `POST /api/csv/import/{dataset}` | 上传 CSV 文件体；`?mode=skip_existing` 或 `?mode=fail_existing` |
| `POST /api/csv/import-archive` | 上传 ZIP 压缩包，内含多个 CSV 数据集；`?mode=skip_existing` 或 `?mode=fail_existing` |

- 这些接口都需要 `Authorization: Bearer <session_token>`，且需要管理员权限。
- 上传使用 `Content-Type: text/csv`，编码为 UTF-8；也接受 `application/csv`、`application/vnd.ms-excel` 和 `application/octet-stream`。
- 压缩包上传使用 `Content-Type: application/zip`（也接受 `application/x-zip-compressed`、`application/x-zip`、`application/octet-stream`）；ZIP 内只读取 `.csv` 文件，按数据集依赖顺序逐个导入，结果在 `data.files` 中逐文件返回。
- 导出响应带 `Content-Disposition: attachment` 和 UTF-8 BOM，文件名形如 `students-20261223-120000.csv`。
- 导入成功返回统一 JSON envelope，逐行错误在 `data.errors` 中。
- 通用 JSON 路由 `POST /api/admin/export_csv`、`POST /api/admin/import_csv` 同样可用，适合前端在 JSON 中传 CSV 字符串。
- 通用 JSON 路由 `POST /api/admin/import_csv_archive` 也可用，请求体为 `{"archive":"<ZIP 的标准 base64>","mode":"skip_existing"}`；直接上传 ZIP 文件推荐用 `POST /api/csv/import-archive`。
- 默认请求体上限为 1 MB，可通过 `--max-body-bytes` 调整。

完整数据集、列定义与导入语义见 [../docs/csv-import-export.md](../docs/csv-import-export.md)。

## 认证

先登录获取会话令牌：

```powershell
$login = Invoke-RestMethod -Method Post `
  -Uri 'http://127.0.0.1:8080/api/auth/login' `
  -ContentType 'application/json' `
  -Body '{"username":"admin","password":"<应用管理员口令>"}'

$token = $login.data.session_token
```

后续请求在请求头中携带：

```text
Authorization: Bearer <session_token>
```

也可以使用 `X-Session-Token` 头。`token` 参数由网关头自动注入，请求体里不要再传。

不需要令牌的方法只有：

- `auth.login`
- `auth.submit_registration`

其余 Facade 方法的第一个 `token` 参数由网关根据请求头注入。

## 请求体

网关按 Facade 方法的参数名和类型注解自动构造 DTO。

### 单个 DTO 参数：直接传 DTO 字段

大多数写操作只有一个 `request` 参数，请求体可以直接是 DTO 的字段：

```powershell
Invoke-RestMethod -Method Post `
  -Uri 'http://127.0.0.1:8080/api/admin/create_college' `
  -Headers @{ Authorization = "Bearer $token" } `
  -ContentType 'application/json' `
  -Body '{"college_code":"CS","college_name":"计算机学院"}'
```

也可以显式包在参数名下，效果相同：

```json
{
  "request": {
    "college_code": "CS",
    "college_name": "计算机学院"
  }
}
```

### 多个参数：按参数名传

例如 `admin.get_person(token, person_id)`：

```json
{"person_id": 1}
```

例如 `counselor.list_class_students(token, class_id, page)`：

```json
{
  "class_id": 1,
  "page": {"page": 1, "page_size": 20}
}
```

嵌套 DTO、`date`、`Decimal`、`tuple[DTO, ...]`、可选字段都按 DTO 类型注解自动转换。日期使用 ISO 字符串，DECIMAL 可以使用 JSON 字符串或数字。

无参数的接口（如 `admin.list_roles`）可以不传请求体、传空请求体或传 `{}`。带请求体的 `POST` 必须使用：

```text
Content-Type: application/json
```

字符集必须为 UTF-8。

## 响应

成功响应统一为：

```json
{
  "ok": true,
  "data": {}
}
```

`data` 是原 Facade 返回的 DTO、`OperationResult`、`PageResult`、列表或标量经过稳定序列化后的结果。

错误响应统一为：

```json
{
  "ok": false,
  "error": {
    "code": "PERMISSION_DENIED",
    "message": "当前账号缺少所需权限",
    "details": {}
  }
}
```

HTTP 状态映射：

| HTTP | error.code |
| --- | --- |
| 400 | `INVALID_ARGUMENT` |
| 401 | `UNAUTHENTICATED` |
| 403 | `PERMISSION_DENIED` |
| 404 | `NOT_FOUND`、`ROUTE_NOT_FOUND` |
| 405 | `METHOD_NOT_ALLOWED`（带 `Allow` 头） |
| 409 | `CONFLICT`、`IDEMPOTENCY_CONFLICT` |
| 413 | `REQUEST_TOO_LARGE` |
| 415 | `UNSUPPORTED_MEDIA_TYPE` |
| 422 | `BUSINESS_RULE` |
| 500 | `DATABASE_ERROR`、`INTERNAL_ERROR` |
| 503 | `SERVICE_UNAVAILABLE` |

未知 Facade 或方法返回 `404 ROUTE_NOT_FOUND`；已知路由使用错误 HTTP 方法返回 `405 METHOD_NOT_ALLOWED`。

## 测试

```powershell
$env:PYTHONPATH = (Get-Location).Path
python -m unittest discover -s academic_http/tests -p "test_*.py" -v
```

传输层测试使用 fake Facade，不依赖 WKGDB；真实后端联调按根目录 README 启动 WKGDB 后即可进行。HTTP 网关只做路由、鉴权头注入、DTO 编解码和错误映射，业务规则仍由 `academic_backend` 执行。
