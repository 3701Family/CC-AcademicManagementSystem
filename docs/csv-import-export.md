# CSV 批量导入导出

CSV 功能只改后端，同时提供 Python 原生 Facade 接口和 HTTP 接口。覆盖 15 个管理员批量维护的基础数据集；学生选课、教师录入成绩等业务流程仍走原有业务接口。

当前系统提供**单数据集 CSV 导入**和 **ZIP 压缩包批量导入**两个入口，覆盖下面这 15 种基础数据类型。压缩包导入会按数据集依赖顺序逐个解析包内的每个 CSV，并返回逐文件结果。报表中心导出和辅导员候选名单导出只有导出，没有对应的导入接口；选课、成绩等业务数据暂不支持 CSV 批量导入。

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

教师所属院系是外键，模板与导出使用 `college_code` 引用 `colleges` 中已存在的学院（教师表 `college_id → college.college_id`）；旧版 CSV 仍带 `department` 文本时，仅在能按学院名称或编码唯一匹配时作为兼容回退。

## Python 原生 API

所有方法挂在 `admin` 门面下，需要管理员权限。

```python
from pathlib import Path

from academic_backend import create_backend
from academic_backend.interfaces.dto.data_transfer import (
    CsvArchiveImportRequest,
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

# 压缩包批量导入：ZIP 里可放多个 <dataset>.csv，依赖顺序由后端决定
archive_result = backend.admin.import_csv_archive(
    token,
    CsvArchiveImportRequest(
        archive=Path("academic-data.zip").read_bytes(),
        mode="skip_existing",
    ),
)
for item in archive_result.files:
    print(item.dataset, item.status, item.error)
print(archive_result.created_rows, archive_result.error_rows)
```

返回结构：

- `CsvExportDTO`：`dataset`、`file_name`、`columns`、`row_count`、`content`
- `CsvImportResultDTO`：`dataset`、`mode`、`total_rows`、`created_rows`、`skipped_rows`、`error_rows`、`errors`、`errors_truncated`
- `CsvImportErrorDTO`：`row`、`field`、`message`
- `CsvArchiveImportRequest`：`archive`（ZIP 的 `bytes`）、`mode`
- `CsvArchiveImportResultDTO`：`mode`、`total_files`、`completed_files`、`failed_files`、`total_rows`、`created_rows`、`skipped_rows`、`error_rows`、`files`、`ignored_files`、`audit_id`
- `CsvArchiveFileResultDTO`：`file_name`（ZIP 内路径）、`dataset`、`status`、`result`（单文件 `CsvImportResultDTO`，文件级失败时为 `None`）、`error_code`、`error`

`mode` 支持：

- `skip_existing`（默认）：自然键已存在时跳过
- `fail_existing`：自然键已存在时记为错误行

导入不会更新已有记录，只创建新记录；已有记录按自然键跳过或报错。

## ZIP 压缩包批量导入

`admin.import_csv_archive(token, CsvArchiveImportRequest(archive=<ZIP bytes>, mode="skip_existing"))` 把多个数据集放在一个 ZIP 中一次提交。每个 CSV 仍逐文件交给现有 `import_csv` 解析和导入，因此列校验、自然键、引用解析、逐行错误、权限和审计与单表导入完全一致。

### 文件命名与处理顺序

- 仅支持 ZIP（`PK` 格式）；文件必须放在 ZIP 中，`.csv` 后缀大小写不敏感。
- 按文件名的 basename 识别数据集；规范名（`students`、`teachers`、`offering_teachers` 等）不区分大小写。常见英文单数名也会映射到对应数据集：`college`、`major`、`class`、`person`、`account`、`counselor`、`teacher`、`student`、`course`、`prerequisite`、`semester`、`classroom`、`offering`、`offering_teacher`、`schedule`。系统导出的 `<dataset>-YYYYMMDD-HHMMSS.csv` 和模板 `<dataset>-template.csv` 也可直接放入 ZIP（如 `students-20261224-120000.csv`、`Teachers-template.csv`）。
- CSV 可以放在 ZIP 根目录，也可以放在任意子目录（如 `tables/students.csv`、`tables/Teacher.csv`）；路径只用于识别 basename，不要求目录名与数据集名一致。
- 非 `.csv` 文件、以点开头的隐藏文件、`__MACOSX/` 平台元数据会被忽略，路径会列在结果的 `ignored_files` 中。
- 不认识的 CSV 文件名、同一数据集出现多个文件（例如同时有 `students.csv` 和 `Student.csv`）、非法/绝对/含 `..` 的 ZIP 路径、加密条目、条目过多或解压体积过大，会作为整个压缩包的 `ValidationError` 在**导入任何数据前**拒绝。
- 不需要包含全部 15 个数据集；缺少的父表可能让后续行在逐行校验中报引用错误。只要识别到至少一个数据集即可。
- 不依赖 ZIP 条目顺序。导入固定按依赖顺序执行：`colleges → majors → classes → persons → accounts → counselors → teachers → students → courses → prerequisites → semesters → classrooms → offerings → offering_teachers → schedules`；`files` 也按这个顺序返回。

### 逐文件结果

每个文件的 `status`：

| status | 含义 |
| --- | --- |
| `completed` | 文件完成导入且没有错误行（`error_rows == 0`；`skip_existing` 的跳过也算完成） |
| `completed_with_errors` | 文件已完成导入，但有逐行错误；详细行号在 `result.errors` |
| `failed` | 文件级解析/校验失败（如缺少必填列、空 CSV、非 UTF-8）；`result` 为 `None`，看 `error` / `error_code` |

- 某个文件 `failed` 后**继续处理其余文件**。例如缺少 `majors.csv` 不会阻止后续 `courses.csv` 本身导入，但依赖该专业的行可能出现在 `result.errors` 中。
- 汇总字段：`total_files = completed_files + failed_files`；`completed_files` 包含 `completed_with_errors`。`total_rows`、`created_rows`、`skipped_rows`、`error_rows` 只汇总 `completed*` 文件的结果；文件级失败的无法统计行数。
- 文件级 `error_code` 目前是 `INVALID_ARGUMENT`（如缺列、空文件、非法 UTF-8）；逐行错误仍是原 `CsvImportErrorDTO`（`row`、`field`、`message`）。
- **不是全局事务**：与单表导入一样，逐行失败不回滚之前成功的行；一个文件失败也不会撤回前面已经导入的文件。需要回滚时依靠导入前备份或手工清理。每个数据集仍各自会产生 `data.csv.import` 审计；一次压缩包处理另记一条 `data.csv.archive.import` 汇总审计，`audit_id` 返回该编号。
- 安全上限：ZIP 条目最多 256 个，解压后单个 CSV 最大 16 MiB，所有 CSV 解压后总大小最大 64 MiB。ZIP 压缩包本身还受 HTTP 请求体上限（默认 1 MB，可用 `--max-body-bytes` 调大）约束。

## HTTP API

### 通用 JSON 路由

新增的 `admin` 方法会自动出现在现有网关中：

```text
POST /api/admin/list_csv_datasets
POST /api/admin/export_csv
POST /api/admin/import_csv
POST /api/admin/import_csv_archive
```

请求体直接是 DTO 字段，鉴权仍然使用 `Authorization: Bearer <session_token>`。
`import_csv_archive` 的通用 JSON 请求把 ZIP 作为标准 base64 字符串放在 `archive` 字段：`{"archive":"<base64>","mode":"skip_existing"}`；不想自己编码时使用下面的 `POST /api/csv/import-archive` 直接上传 ZIP 文件体。

### CSV 文件接口

| 方法与路径 | 说明 |
| --- | --- |
| `GET /api/csv/datasets` | 返回数据集、列和必填列 |
| `GET /api/csv/export/{dataset}` | 直接下载 CSV 文件；`?template=1` 只导出表头 |
| `POST /api/csv/import/{dataset}` | 直接上传 CSV 文件体；`?mode=skip_existing` 或 `?mode=fail_existing` |
| `POST /api/csv/import-archive` | 直接上传 ZIP 压缩包；`?mode=skip_existing` 或 `?mode=fail_existing` |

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

# 上传包含多个数据集的 ZIP 压缩包（如 colleges.csv、students.csv、teachers.csv）
Invoke-WebRequest `
  -Method Post `
  -Uri 'http://127.0.0.1:8080/api/csv/import-archive?mode=skip_existing' `
  -Headers @{ Authorization = "Bearer $token" } `
  -ContentType 'application/zip' `
  -InFile 'academic-data.zip' |
  Select-Object -ExpandProperty Content
```

CSV 上传使用 `Content-Type: text/csv`（也接受 `application/csv`、`application/vnd.ms-excel`、`application/octet-stream`），文件编码必须为 UTF-8。响应仍是统一 JSON envelope，错误行会带 CSV 行号。

压缩包上传使用 `Content-Type: application/zip`（也接受 `application/x-zip-compressed`、`application/x-zip`、`application/octet-stream`），响应是统一 JSON envelope，`data.files` 里逐文件列出每个数据集的 `status`、单表结果或文件级错误；整体校验通过但某个文件 `failed` 时 HTTP 仍返回 200，需要检查逐文件结果和汇总计数。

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
- 每次导出或单表导入会记录一条 `data.csv.export` 或 `data.csv.import` 审计；压缩包导入还会额外记录一条 `data.csv.archive.import` 汇总审计（每个文件仍各自写 `data.csv.import`）。逐行业务写入仍按原有服务记录审计。
- 导出账号绝不会返回 `password_hash` 或明文口令。
