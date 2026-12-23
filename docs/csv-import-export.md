# CSV 批量导入导出

CSV 功能只改后端，同时提供 Python 原生 Facade 接口和 HTTP 接口。覆盖 15 个管理员批量维护的基础数据集；学生选课、教师录入成绩等业务流程仍走原有业务接口。

当前系统的 CSV 批量导入**只有这一个入口、这 15 种基础数据类型**，已全部列入下表。报表中心导出和辅导员候选名单导出只有导出，没有对应的导入接口；选课、成绩等业务数据暂不支持 CSV 批量导入。

> 需要填写 CSV 模板？请先看 **[CSV 模板填写指南](csv-template-guide.md)**：逐列说明 15 个数据集的必填项、默认值、枚举、自然键、引用关系，并附可直接照抄的完整示例。本文档侧重接口与导出导入机制。

## 支持的数据集

| 数据集 | 内容 | 必填列 |
| --- | --- | --- |
| `colleges` | 学院 | `college_code`, `college_name` |
| `majors` | 专业 | `college_code`, `major_code`, `major_name` |
| `classes` | 班级 | `major_code`, `class_code`, `class_name`, `grade_year` |
| `persons` | 人员 | `full_name` |
| `accounts` | 账号 | `username`；新账号需 `password` |
| `counselors` | 辅导员 | `employee_no` |
| `teachers` | 教师 | `employee_no` |
| `students` | 学生 | `student_no`, `major_code`, `admission_year` |
| `courses` | 课程 | `course_code`, `course_name`, `college_code`, `credits`, `total_hours` |
| `prerequisites` | 先修关系 | `course_code`, `prerequisite_course_code` |
| `semesters` | 学期 | `semester_code`, `academic_year`, `term`, `start_date`, `end_date` |
| `classrooms` | 教室 | `building`, `room_number`, `capacity` |
| `offerings` | 教学班 | `semester_code`, `course_code`, `section_no`, `capacity` |
| `offering_teachers` | 教学班聘任教师 | `semester_code`, `course_code`, `section_no` |
| `schedules` | 排课 | `semester_code`, `course_code`, `section_no`, `building`, `room_number`, `weekday`, `start_period`, `end_period`, `start_week`, `end_week` |

导入账号、教师、学生和辅导员时，人员通过 `person_id`、`person_id_number`（身份证号）、`person_email` 或 `person_full_name`/`full_name` 关联。导出文件会同时带这些人员字段。人员引用可以按身份证号或邮箱跨库生效。

## Python 原生 API

所有方法挂在 `admin` 门面下，需要管理员权限。

```python
from academic_backend import create_backend
from academic_backend.interfaces.dto.data_transfer import (
    CsvExportRequest,
    CsvImportRequest,
)
from academic_backend.interfaces.dto.identity import LoginRequest

backend = create_backend()
token = backend.auth.login(
    LoginRequest(username="admin", password="<管理员口令>")
).session_token

datasets = backend.admin.list_csv_datasets(token)

# 导出 CSV 内容，content 为带 UTF-8 BOM 的字符串
exported = backend.admin.export_csv(
    token, CsvExportRequest(dataset="students")
)
print(exported.file_name, exported.row_count)

# 只导出表头模板
template = backend.admin.export_csv(
    token, CsvExportRequest(dataset="students", template=True)
)

# 导入 CSV 内容
result = backend.admin.import_csv(
    token,
    CsvImportRequest(
        dataset="colleges",
        content="college_code,college_name\nCS,计算机学院\n",
        mode="skip_existing",
    ),
)
print(result.created_rows, result.skipped_rows, result.error_rows)
```

返回结构：

- `CsvExportDTO`：`dataset`、`file_name`、`columns`、`row_count`、`content`
- `CsvImportResultDTO`：`dataset`、`mode`、`total_rows`、`created_rows`、`skipped_rows`、`error_rows`、`errors`、`errors_truncated`
- `CsvImportErrorDTO`：`row`、`field`、`message`

`mode` 支持：

- `skip_existing`（默认）：自然键已存在时跳过
- `fail_existing`：自然键已存在时记为错误行

导入不会更新已有记录，只创建新记录；已有记录按自然键跳过或报错。

## HTTP API

### 通用 JSON 路由

新增的 `admin` 方法会自动出现在现有网关中：

```text
POST /api/admin/list_csv_datasets
POST /api/admin/export_csv
POST /api/admin/import_csv
```

请求体直接是 DTO 字段，鉴权仍然使用 `Authorization: Bearer <session_token>`。

### CSV 文件接口

| 方法与路径 | 说明 |
| --- | --- |
| `GET /api/csv/datasets` | 返回数据集、列和必填列 |
| `GET /api/csv/export/{dataset}` | 直接下载 CSV 文件；`?template=1` 只导出表头 |
| `POST /api/csv/import/{dataset}` | 直接上传 CSV 文件体；`?mode=skip_existing` 或 `?mode=fail_existing` |

示例：

```powershell
$token = "<session_token>"

# 下载学生 CSV
Invoke-WebRequest `
  -Uri 'http://127.0.0.1:8080/api/csv/export/students' `
  -Headers @{ Authorization = "Bearer $token" } `
  -OutFile 'students.csv'

# 上传学院 CSV
Invoke-WebRequest `
  -Method Post `
  -Uri 'http://127.0.0.1:8080/api/csv/import/colleges?mode=skip_existing' `
  -Headers @{ Authorization = "Bearer $token" } `
  -ContentType 'text/csv' `
  -InFile 'colleges.csv' |
  Select-Object -ExpandProperty Content
```

CSV 上传使用 `Content-Type: text/csv`（也接受 `application/csv`、`application/vnd.ms-excel`、`application/octet-stream`），文件编码必须为 UTF-8。响应仍是统一 JSON envelope，错误行会带 CSV 行号。

默认 HTTP 请求体上限是 1 MB，可用 `python -m academic_http --max-body-bytes <字节数>` 调整。

## 列与导入顺序

推荐按依赖顺序导入：

```text
colleges -> majors -> classes -> persons -> accounts
         -> counselors / teachers / students
         -> courses -> prerequisites -> semesters -> classrooms
         -> offerings -> offering_teachers -> schedules
```

说明：

- 表头不区分大小写，空格和短横线会归一化为下划线；导出的 CSV 和模板可以直接重新导入。
- 多余列会被忽略；缺少必填列会拒绝整份文件。
- `*_id` 列主要用于导出核对，导入时优先使用编码、工号、学号、人员身份字段等自然键。
- 导出账号不包含口令；模板中 `password` 列用于创建新账号。已有账号会跳过。
- 学院、专业、班级、课程、教室、教师、学生等创建接口当前不接收状态字段，因此导入创建为默认状态；需要停用或变更状态时使用现有业务接口。
- 课程、教学班、先修关系、教师聘任、排课、人员、账号等重复数据都按自然键判断。
- 单行失败不会回滚之前已成功的行；失败行通过 `row`、`field`、`message` 返回。当前最多返回前 1000 条错误，`errors_truncated` 表示是否截断。

> 各列的具体填写方式、示例与常见报错见 [CSV 模板填写指南](csv-template-guide.md)。

## 权限与审计

- 所有 CSV 方法要求 `admin.all` 权限，普通学生/教师/辅导员调用会返回 403。
- 每次导出/导入会记录一条 `data.csv.export` 或 `data.csv.import` 审计；逐行业务写入仍按原有服务记录审计。
- 导出账号绝不会返回 `password_hash` 或明文口令。
