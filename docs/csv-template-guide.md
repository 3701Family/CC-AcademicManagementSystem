# CSV 模板填写指南

本指南面向使用「管理中心 → 数据交换 → CSV 导入导出」的管理员，说明 15 个数据集的空白模板每一列该填什么、哪些能留空、值要符合什么规则，以及各数据集之间的引用顺序。

模板文件本身只有表头，不含示例数据。填写时以本指南为准。

> **覆盖范围（先看这里）**：当前系统的 CSV 导入入口都在「管理中心 → 数据交换 → CSV 导入导出」：既可逐个数据集上传/粘贴，也可把多个 CSV 放进同一个 ZIP 在上方「ZIP 批量导入」一次提交。它支持的**全部 15 种类型**都已在下文逐一说明，没有遗漏：学院、专业、班级、人员、账号、辅导员、教师、学生、课程、先修关系、学期、教室、教学班、教学班聘任教师、排课。
> 报表中心、辅导员奖学金候选名单的 CSV 是**导出功能**，不能导入；选课、成绩、评价、申请审批等业务数据当前没有 CSV 批量导入接口，需使用对应业务页面。

## 一、最简操作流程

1. 用管理员账号登录，进入「管理中心 → 数据交换 → CSV 导入导出」。
2. 在左侧选择要维护的数据集，点击「下载空白模板」。模板第一行就是表头。
3. 保留第一行表头，从第二行开始逐行填写；不要新增标题行、说明行或合计行。
4. 保存为 **UTF-8 编码、逗号分隔的 CSV 文件**。Excel 中请选择「CSV UTF-8（逗号分隔）(*.csv)」。
5. 回到页面，选择「上传文件」或「粘贴文本」，确认重复处理方式，点击「开始导入」。
6. 看导入结果：`新建` 表示成功新增，`跳过` 表示已存在且当前模式为跳过，`错误` 会列出行号、字段名和原因。
7. 也可把多个填好的 CSV 放进同一个 ZIP（每个数据集一个 CSV，文件名用 `colleges.csv`、`students.csv` 等模板名，可带子目录），在页面上方「ZIP 批量导入」选择该 ZIP 后一次提交。系统会按依赖顺序逐个处理并给出逐文件结果；它不是全局事务，文件或行失败不会回滚此前成功的内容。非 CSV、隐藏文件和 `__MACOSX/` 会被忽略；含不认识的 CSV 文件名或**同一数据集两个文件**时整包会在导入前被拒绝。

> 建议先按依赖顺序导入：  
> 学院 → 专业 → 班级 → 人员 → 账号 → 辅导员 / 教师 / 学生 → 课程 → 先修关系 → 学期 → 教室 → 教学班 → 教学班聘任 → 排课。

## 二、所有数据集通用的填写规则

### 1. 文件格式

- **单个 CSV 只放一个数据集**。例如学院 CSV 里不要混入专业行；ZIP 中每个 CSV 也只对应一个数据集。
- 第一行必须是表头。列名不区分大小写，连续空格或短横线会归一化为下划线；建议直接使用模板的列名，不要自创别名。
- 缺少任一「必填列」、表头存在空列名，或归一化后有重复列名时，整份文件会被拒绝。多余列（不在模板中的列）会被忽略，因此导出的完整 CSV 也可以重新导入。
- 数据行的字段数不能多于表头，否则该行会报「该行列数多于表头」；字段数少于表头时，缺少的尾部字段按空值处理。
- 空行会被忽略。所有字段首尾的空格都会被去掉；口令也不要依赖首尾空格。
- 字段中有英文逗号、换行或双引号时，用英文双引号包住整个字段，字段内的双引号写成两个双引号。  
  例如：`CS101,"程序设计基础,含实验",CS,4,64,专业必修,`
- 日期格式固定为 `YYYY-MM-DD`；布尔值建议写 `true` / `false`；整数直接写数字；小数用英文句点，不要写千分位或百分号。
- 确保 Excel 没有把编码/学号转成科学计数法或删掉前导零。例如 `001`、`20240001` 等最好把单元格先设为文本再保存。
- 文件编码必须是 UTF-8（带不带 BOM 都可以）。保存时不要选「ANSI」「GBK」或「Unicode 文本」。

### 2. 编码类字段的通用格式

`college_code`、`major_code`、`class_code`、`course_code`、`semester_code` 这 5 个编码字段：

- 2–50 位，必须以字母或数字开头；可用英文字母、数字、下划线 `_`、点 `.`、短横线 `-`。
- 建议全系统统一使用大写（如 `CS`、`CS101`）。
- 各数据集的自然键匹配区分大小写，`CS101` 和 `cs101` 会被当作两个不同编码。请勿混用大小写。

`student_no`、`employee_no`（学号、工号）：

- 3–51 位，必须以字母或数字开头；可用英文字母、数字、下划线 `_`、短横线 `-`。
- 不要写空格、中文或斜杠。

`username`（账号）：

- 3–50 位；写入后会统一转为小写，只允许小写字母、数字、下划线 `_`、点 `.`、短横线 `-`，且首字符只能是字母或数字。
- 密码长度 8–128 位，必须同时包含字母和数字。

`section_no`（教学班号）、`building`、`room_number`、`academic_year` 等为普通文本，去掉首尾空格后使用。  
`section_no` 建议保留前导零，如 `01`；`01` 和 `1` 是两个不同的教学班号。

### 3. 重复记录怎么处理

导入**只新增，不更新**已有记录。无论选哪种模式，都不会用 CSV 内容覆盖已有记录。

- `skip_existing`（默认）：发现已存在时跳过该行，不计错误。
- `fail_existing`：发现已存在时把该行记为错误，但不会中止后面的行。

各数据集的「已存在」判断依据（自然键）：

| 数据集 | 判定已存在的依据 |
| --- | --- |
| `colleges` | `college_code` |
| `majors` | `major_code` |
| `classes` | `class_code` |
| `persons` | `id_number`、`email`（不区分大小写）或 `person_id` 指向已有人员；姓名不用于判定重复 |
| `accounts` | `username` 已使用，或该人员已经拥有账号 |
| `counselors` | `employee_no` |
| `teachers` | `employee_no` |
| `students` | `student_no` 已存在，或该人员已有学生档案 |
| `courses` | `course_code` |
| `prerequisites` | `(course_code, prerequisite_course_code)` 这对课程已存在 |
| `semesters` | `semester_code` |
| `classrooms` | `(building, room_number)` 同时相同 |
| `offerings` | `(semester_code, course_code, section_no)` 同时相同 |
| `offering_teachers` | 该教学班已经聘任该教师 |
| `schedules` | 该教学班在 `(weekday, start_period, start_week)` 已有排课 |

### 4. 引用其他数据集

- 大多数情况下，被引用的学院、专业、班级、课程、教师、人员等**必须先存在**。如果没有，先在对应数据集导入，再回来导入本数据集。
- 引用优先使用编码、工号、学号、姓名等自然键；`*_id` 列通常只是导出时用于核对，可以留空。例外：`person_id`、`teacher_id` 等也可以作为引用，但模板中已有自然键列时建议填自然键。
- 引用的对象应处于可用的正常状态（例如已停用的学院、专业、班级不能用于新记录）。
- 同一文件按从上到下逐行处理：某行失败后，后面依赖该行创建结果的行也会失败。建议先修正前置数据，再重新导入错误行。
- 单行失败不会回滚之前已成功的行，也不会回滚同一文件中更早成功的行。

### 5. 关于 `*_id`、导出列和口令

- 完整导出的 CSV 会多出 `*_id`、`status` 等核对列；重新导入时这些多余列会被忽略。
- `accounts` 的导出文件**不含口令**。如果要新建账号，必须先在模板补上符合规则的 `password`；只把导出的账号 CSV 原样导回去只会触发跳过/已存在。
- 导入成功后建议删除含初始口令的 CSV 文件，避免口令留在共享目录。

### 6. 结果里的数字代表什么

- `数据总行数`：除表头外参与处理的行数（空行不计）。
- `新建行`：本次真正插入的记录数。
- `跳过行`：`skip_existing` 模式下因已存在而跳过的行数。
- `错误行`：字段错误、引用不存在、违反约束等的行数。
- 错误里的 `CSV 行号` 是原文件中的物理行号：表头是第 1 行，第一条数据通常是第 2 行；如果字段内含换行，行号会按实际行数顺延。
- 一次最多返回前 1000 条错误明细；更多错误只计入数量。

## 三、15 个数据集逐列说明

下面各表的「必填」以 `*` 标记。未标 `*` 的列可整列删除或留空。  
「默认」指留空时系统采用的值。

### 1. 学院 `colleges`

字段最少的基础数据集。先有学院，才能建专业和课程。

| 列名 | 必填 | 说明 | 示例 |
| --- | --- | --- | --- |
| `college_code` | * | 学院编码，全系统唯一；2–50 位编码 | `CS` |
| `college_name` | * | 学院名称 | `计算机科学与技术学院` |

```csv
college_code,college_name
CS,计算机科学与技术学院
```

### 2. 专业 `majors`

| 列名 | 必填 | 说明 | 示例 |
| --- | --- | --- | --- |
| `college_code` | * | 所属学院编码，必须是已存在的学院 | `CS` |
| `major_code` | * | 专业编码，全系统唯一；2–50 位编码 | `CS01` |
| `major_name` | * | 专业名称 | `计算机科学与技术` |
| `degree` |  | 学位名称，自由文本 | `工学学士` |
| `duration_years` |  | 学制（年），整数，2–8；默认 `4` | `4` |

```csv
college_code,major_code,major_name,degree,duration_years
CS,CS01,计算机科学与技术,工学学士,4
```

### 3. 班级 `classes`

行政班。班级的预计毕业年份会随专业学制自动推算。

| 列名 | 必填 | 说明 | 示例 |
| --- | --- | --- | --- |
| `major_code` | * | 所属专业编码，必须是已存在的专业 | `CS01` |
| `class_code` | * | 班级编码，全系统唯一；2–50 位编码 | `CS2401` |
| `class_name` | * | 班级名称 | `计算机2401班` |
| `grade_year` | * | 年级（入学年份），整数，1900–2200 | `2024` |
| `expected_graduation_year` |  | 预计毕业年份；留空自动等于 `grade_year + 专业学制`；如果填写，必须正好相等 | `2028` |

```csv
major_code,class_code,class_name,grade_year,expected_graduation_year
CS01,CS2401,计算机2401班,2024,2028
```

### 4. 人员 `persons`

先建立人员档案，账号、辅导员、教师、学生再引用。

| 列名 | 必填 | 说明 | 示例 |
| --- | --- | --- | --- |
| `person_id` |  | 已有人员的 ID；如果填写的 ID 已存在，该行会按重复处理；不能用来指定新 ID。新人员请留空 | 留空 |
| `full_name` | * | 姓名 | `张小明` |
| `gender` |  | 性别，自由文本，可选填 `男` / `女` | `男` |
| `birth_date` |  | 出生日期，`YYYY-MM-DD` | `2006-03-15` |
| `phone` |  | 联系电话 | `13800000001` |
| `email` |  | 邮箱；引用时按忽略大小写匹配；有重复邮箱时引用会报「对应多条人员记录」 | `zhangxm@example.edu` |
| `id_number` |  | 身份证号/证件号；与 `email` 一样用于后续人员引用 | `110101200603150011` |

判定已存在：`id_number` 命中、`email` 命中，或 `person_id` 指向已有人员。同名不会自动判重，但后续按姓名引用时如果有重名会报错；建议尽量填写身份证号或邮箱，或者后续用 `person_id`。

```csv
person_id,full_name,gender,birth_date,phone,email,id_number
,张小明,男,2006-03-15,13800000001,zhangxm@example.edu,110101200603150011
,李老师,男,1985-01-01,13800000002,li@example.edu,110101198501010013
,陈老师,女,1988-02-02,13800000003,chen@example.edu,110101198802020014
,王老师,女,1980-01-01,13800000004,wang@example.edu,110101198001010012
```

### 5. 账号 `accounts`

用于给已有人员创建登录账号。**每个人员只能有一个账号**。

| 列名 | 必填 | 说明 | 示例 |
| --- | --- | --- | --- |
| `username` | * | 登录名，3–50 位，规则见上文；系统统一按小写处理 | `zhangxm` |
| `password` | *（新账号） | 初始口令，8–128 位且同时含字母和数字。只在新建时使用，导出不会带出 | `ChangeMe2026` |
| `person_id` | 人员引用四选一 | 已有人员 ID；与其他身份列同时填写时，优先按身份证号、邮箱、姓名匹配，所以请保证都指向同一人 | 留空 |
| `person_full_name` | 同上 | 人员姓名（账号模板用 `person_full_name`，不是 `full_name`） | `张小明` |
| `person_id_number` | 同上 | 人员身份证号/证件号 | `110101200603150011` |
| `person_email` | 同上 | 人员邮箱（不区分大小写） | `zhangxm@example.edu` |
| `role_codes` |  | 要授予的角色编码，多个用分号 `;` 分隔。系统内置的常用角色为 `admin`、`student`、`teacher`、`counselor`，也可以使用系统中已有的自定义角色编码；留空表示建号但不赋予角色 | `student` |

人员引用的查序是：`person_id_number` → `person_email` → `person_full_name`；填了身份字段却找不到人时会报「找不到对应人员」，不会再退回去用 `person_id`。

```csv
username,password,person_id,person_full_name,person_id_number,person_email,role_codes
zhangxm,ChangeMe2026,,张小明,110101200603150011,zhangxm@example.edu,student
```

多角色示例：`teacher;counselor`（用英文分号分隔，不要用中文分号）。

### 6. 辅导员 `counselors`

| 列名 | 必填 | 说明 | 示例 |
| --- | --- | --- | --- |
| `employee_no` | * | 辅导员工号，3–51 位编号；在辅导员中唯一 | `C0001` |
| `person_id` | 人员引用四选一 | 已有人员 ID | 留空 |
| `full_name` | 同上 | 人员姓名（此处列名为 `full_name`） | `王老师` |
| `person_id_number` | 同上 | 人员身份证号/证件号 | `110101198001010012` |
| `person_email` | 同上 | 人员邮箱 | `wang@example.edu` |
| `title` |  | 职称/说明，自由文本 | `辅导员` |
| `hire_date` |  | 入职日期，`YYYY-MM-DD` | `2020-09-01` |

人员引用规则与账号相同：优先按 `person_id_number`、`person_email`、`full_name` 匹配，建议填其中一个唯一标识。人员必须先导入。

```csv
employee_no,person_id,full_name,person_id_number,person_email,title,hire_date
C0001,,王老师,110101198001010012,wang@example.edu,辅导员,2020-09-01
```

### 7. 教师 `teachers`

| 列名 | 必填 | 说明 | 示例 |
| --- | --- | --- | --- |
| `employee_no` | * | 教师工号，3–51 位编号；在教师中唯一 | `T0001` |
| `person_id` | 人员引用四选一 | 已有人员 ID | 留空 |
| `full_name` | 同上 | 人员姓名（此处列名为 `full_name`） | `李老师` |
| `person_id_number` | 同上 | 人员身份证号/证件号 | `110101198501010013` |
| `person_email` | 同上 | 人员邮箱 | `li@example.edu` |
| `title` |  | 职称，自由文本 | `讲师` |
| `college_code` |  | 所属学院编码，必须是已存在的学院；留空则不关联学院 | `CS` |
| `hire_date` |  | 入职日期，`YYYY-MM-DD` | `2018-09-01` |

```csv
employee_no,person_id,full_name,person_id_number,person_email,title,college_code,hire_date
T0001,,李老师,110101198501010013,li@example.edu,讲师,CS,2018-09-01
T0002,,陈老师,110101198802020014,chen@example.edu,助教,CS,2024-09-01
```

旧版 CSV 的 `department` 文本仍可作为兼容回退：系统会按学院名称或学院编码做唯一匹配，匹配成功才写入 `college_id`；新模板与导出统一使用 `college_code`。

### 8. 学生 `students`

| 列名 | 必填 | 说明 | 示例 |
| --- | --- | --- | --- |
| `student_no` | * | 学号，3–51 位编号，全系统唯一 | `S2024001` |
| `person_id` | 人员引用四选一 | 已有人员 ID | 留空 |
| `full_name` | 同上 | 人员姓名（此处列名为 `full_name`） | `张小明` |
| `person_id_number` | 同上 | 人员身份证号/证件号 | `110101200603150011` |
| `person_email` | 同上 | 人员邮箱 | `zhangxm@example.edu` |
| `major_code` | * | 专业编码，必须是已存在且正常状态的专业 | `CS01` |
| `admission_year` | * | 入学年份，整数，1900–2200 | `2024` |
| `class_code` |  | 初始行政班编码。留空则不编班；填写时班级必须存在、属于该专业且可用 | `CS2401` |
| `study_status` |  | 学籍状态，默认 `active`；可选 `active`（在读）、`suspended`（休学）、`leave`（请假）、`graduated`（已毕业）、`withdrawn`（已退学） | `active` |

```csv
student_no,person_id,full_name,person_id_number,person_email,major_code,admission_year,class_code,study_status
S2024001,,张小明,110101200603150011,zhangxm@example.edu,CS01,2024,CS2401,active
```

### 9. 课程 `courses`

| 列名 | 必填 | 说明 | 示例 |
| --- | --- | --- | --- |
| `course_code` | * | 课程编码，全系统唯一；2–50 位编码 | `CS101` |
| `course_name` | * | 课程名称 | `程序设计基础` |
| `college_code` | * | 开课学院编码，必须是已存在的学院 | `CS` |
| `credits` | * | 学分，十进制数，大于 0 且不超过 30 | `4` |
| `total_hours` | * | 总学时，整数，1–2000 | `64` |
| `course_type` |  | 课程类型，自由文本，如 `专业必修`、`公共选修` | `专业必修` |
| `description` |  | 课程简介；内含英文逗号时需给整个字段加双引号 | `程序设计入门课程` |

```csv
course_code,course_name,college_code,credits,total_hours,course_type,description
CS101,程序设计基础,CS,4,64,专业必修,程序设计入门课程
CS201,数据结构,CS,4,64,专业必修,线性结构与算法基础
```

### 10. 课程先修关系 `prerequisites`

一行表示「课程 `course_code` 要求先修 `prerequisite_course_code`」。两门课都必须已经导入。

| 列名 | 必填 | 说明 | 示例 |
| --- | --- | --- | --- |
| `course_code` | * | 后续课程编码 | `CS201` |
| `prerequisite_course_code` | * | 先修课程编码；不能与 `course_code` 相同 | `CS101` |
| `min_score` |  | 先修最低成绩，0–100，默认 `60` | `60` |

```csv
course_code,prerequisite_course_code,min_score
CS201,CS101,60
```

### 11. 学期 `semesters`

| 列名 | 必填 | 说明 | 示例 |
| --- | --- | --- | --- |
| `semester_code` | * | 学期编码，全系统唯一；2–50 位编码 | `2026-2027-1` |
| `academic_year` | * | 学年文本，建议写成 `2026-2027` | `2026-2027` |
| `term` | * | 学期序号，只能是整数 `1` 或 `2` | `1` |
| `start_date` | * | 学期开始日期，`YYYY-MM-DD` | `2026-09-01` |
| `end_date` | * | 学期结束日期，`YYYY-MM-DD`，不得早于开始日期 | `2027-01-20` |
| `selection_start` |  | 选课开始日期；必须和 `selection_end` 同时填或同时留空 | `2026-08-20` |
| `selection_end` |  | 选课结束日期；不得早于选课开始日期，且选课开始不能晚于学期结束 | `2026-08-31` |
| `grade_entry_start` |  | 成绩录入开始日期；必须和 `grade_entry_end` 同时填或同时留空；不能早于学期开始 | `2026-12-20` |
| `grade_entry_end` |  | 成绩录入结束日期；不得早于成绩录入开始 | `2027-01-20` |
| `is_current` |  | 是否设为当前学期，默认 `false`。填 `true` 会把之前的当前学期取消并设为本条 | `true` |

```csv
semester_code,academic_year,term,start_date,end_date,selection_start,selection_end,grade_entry_start,grade_entry_end,is_current
2026-2027-1,2026-2027,1,2026-09-01,2027-01-20,2026-08-20,2026-08-31,2026-12-20,2027-01-20,true
```

### 12. 教室 `classrooms`

| 列名 | 必填 | 说明 | 示例 |
| --- | --- | --- | --- |
| `building` | * | 教学楼/建筑名称 | `第一教学楼` |
| `room_number` | * | 房间号 | `101` |
| `capacity` | * | 容量，整数且大于 0 | `60` |
| `room_type` |  | 教室类型；界面常用值：`normal`（普通）、`lab`（实验室）、`multimedia`（多媒体）、`seminar`（研讨室） | `multimedia` |

`building + room_number` 共同确定一间教室，必须唯一。

```csv
building,room_number,capacity,room_type
第一教学楼,101,60,multimedia
```

### 13. 教学班 `offerings`

一行是一个学期内、某门课的一个开课教学班（section）。

| 列名 | 必填 | 说明 | 示例 |
| --- | --- | --- | --- |
| `semester_code` | * | 开课学期编码，必须已存在 | `2026-2027-1` |
| `course_code` | * | 课程编码，必须已存在 | `CS101` |
| `section_no` | * | 教学班号，文本；同一学期同一课程内唯一 | `01` |
| `capacity` | * | 教学班容量，整数且大于 0 | `60` |
| `primary_teacher_employee_no` |  | 主讲教师工号，必须已存在；优先于 `primary_teacher_id` | `T0001` |
| `primary_teacher_id` |  | 主讲教师 ID；不知道工号时才用；填了工号时以工号为准 | 留空 |
| `usual_weight_percent` |  | 平时成绩权重（整数 0–100），默认 `40` | `40` |
| `exam_weight_percent` |  | 考试成绩权重（整数 0–100），默认 `60`；两项之和必须为 100 | `60` |
| `min_students` |  | 最少开班人数，整数，范围 0 到 `capacity`，默认 `0` | `10` |
| `exam_type` |  | 考核方式，自由文本，例如 `闭卷考试`、`课程论文` | `闭卷考试` |
| `remark` |  | 备注 | `示例教学班` |

注意：

- 只填一个权重时，另一项仍然是默认值。例如只把平时权重改为 30，考试权重会按默认 60，两者之和 90，导入会报错。**建议两个权重同时填写。**
- 填了主讲教师（工号或 ID）时，系统会自动生成该教师在本教学班的聘任关系（角色 `lecturer`）。之后再用 `offering_teachers` 导入同一位教师，会被当作已存在而跳过/报错。

```csv
semester_code,course_code,section_no,capacity,primary_teacher_employee_no,primary_teacher_id,usual_weight_percent,exam_weight_percent,min_students,exam_type,remark
2026-2027-1,CS101,01,60,T0001,,40,60,10,闭卷考试,示例教学班
```

### 14. 教学班聘任教师 `offering_teachers`

用于给已存在的教学班追加聘任教师、设定教学角色和工作量。教学班的三个定位列都必须与已导入的教学班一致。

| 列名 | 必填 | 说明 | 示例 |
| --- | --- | --- | --- |
| `semester_code` | * | 学期编码 | `2026-2027-1` |
| `course_code` | * | 课程编码 | `CS101` |
| `section_no` | * | 教学班号 | `01` |
| `teacher_employee_no` | 教师引用二选一 | 教师工号，必须已存在；优先于 `teacher_id` | `T0002` |
| `teacher_id` | 同上 | 教师 ID | 留空 |
| `teaching_role` |  | 教学角色：`lecturer`（主讲）、`assistant`（助教）、`coordinator`（协调）；默认 `lecturer` | `assistant` |
| `workload_hours` |  | 工作量，十进制数且不得为负；默认 `0` | `16` |
| `is_primary` |  | 是否设为该教学班的主讲，默认 `false`；填 `true` 会把 `offerings.primary_teacher` 改为该教师 | `false` |

`is_primary` 只会改教学班的主讲字段，不会删除其他已聘任教师的记录。教学班已聘任该教师时，本行按重复处理。

```csv
semester_code,course_code,section_no,teacher_employee_no,teacher_id,teaching_role,workload_hours,is_primary
2026-2027-1,CS101,01,T0002,,assistant,16,false
```

### 15. 排课 `schedules`

一行是教学班在某个教室、某段周次内的一段上课时间。导入时会检查教室和任课教师的时间冲突。

| 列名 | 必填 | 说明 | 示例 |
| --- | --- | --- | --- |
| `semester_code` | * | 学期编码 | `2026-2027-1` |
| `course_code` | * | 课程编码 | `CS101` |
| `section_no` | * | 教学班号 | `01` |
| `building` | * | 教室所在教学楼，与 `room_number` 一起必须对应已存在的教室 | `第一教学楼` |
| `room_number` | * | 教室房间号 | `101` |
| `weekday` | * | 星期，整数 `1`–`7`（1 = 周一，7 = 周日） | `1` |
| `start_period` | * | 开始节次，整数 1–20 | `1` |
| `end_period` | * | 结束节次，整数 1–20，且不得小于 `start_period` | `2` |
| `start_week` | * | 开始周，整数 1–30 | `1` |
| `end_week` | * | 结束周，整数 1–30，且不得小于 `start_week` | `16` |
| `schedule_type` |  | 排课类型；默认 `lecture`（讲授）；可选 `lab`（实验）、`tutorial`（辅导）、`exam`（考试） | `lecture` |

```csv
semester_code,course_code,section_no,building,room_number,weekday,start_period,end_period,start_week,end_week,schedule_type
2026-2027-1,CS101,01,第一教学楼,101,1,1,2,1,16,lecture
```

## 四、按顺序照抄的一套最小示例

以下示例可以按顺序分别保存为 15 个 CSV 并依次导入。它们只用于说明填法：学校实际编码请替换为自己的值，示例中的人名、证件号、邮箱和初始口令均为虚构，请勿直接用于真实账号。

1. `colleges.csv`

```csv
college_code,college_name
CS,计算机科学与技术学院
```

2. `majors.csv`

```csv
college_code,major_code,major_name,degree,duration_years
CS,CS01,计算机科学与技术,工学学士,4
```

3. `classes.csv`

```csv
major_code,class_code,class_name,grade_year,expected_graduation_year
CS01,CS2401,计算机2401班,2024,2028
```

4. `persons.csv`

```csv
person_id,full_name,gender,birth_date,phone,email,id_number
,张小明,男,2006-03-15,13800000001,zhangxm@example.edu,110101200603150011
,李老师,男,1985-01-01,13800000002,li@example.edu,110101198501010013
,陈老师,女,1988-02-02,13800000003,chen@example.edu,110101198802020014
,王老师,女,1980-01-01,13800000004,wang@example.edu,110101198001010012
```

5. `accounts.csv`

```csv
username,password,person_id,person_full_name,person_id_number,person_email,role_codes
zhangxm,ChangeMe2026,,张小明,110101200603150011,zhangxm@example.edu,student
```

6. `counselors.csv`

```csv
employee_no,person_id,full_name,person_id_number,person_email,title,hire_date
C0001,,王老师,110101198001010012,wang@example.edu,辅导员,2020-09-01
```

7. `teachers.csv`

```csv
employee_no,person_id,full_name,person_id_number,person_email,title,college_code,hire_date
T0001,,李老师,110101198501010013,li@example.edu,讲师,CS,2018-09-01
T0002,,陈老师,110101198802020014,chen@example.edu,助教,CS,2024-09-01
```

8. `students.csv`

```csv
student_no,person_id,full_name,person_id_number,person_email,major_code,admission_year,class_code,study_status
S2024001,,张小明,110101200603150011,zhangxm@example.edu,CS01,2024,CS2401,active
```

9. `courses.csv`

```csv
course_code,course_name,college_code,credits,total_hours,course_type,description
CS101,程序设计基础,CS,4,64,专业必修,程序设计入门课程
CS201,数据结构,CS,4,64,专业必修,线性结构与算法基础
```

10. `prerequisites.csv`

```csv
course_code,prerequisite_course_code,min_score
CS201,CS101,60
```

11. `semesters.csv`

```csv
semester_code,academic_year,term,start_date,end_date,selection_start,selection_end,grade_entry_start,grade_entry_end,is_current
2026-2027-1,2026-2027,1,2026-09-01,2027-01-20,2026-08-20,2026-08-31,2026-12-20,2027-01-20,true
```

12. `classrooms.csv`

```csv
building,room_number,capacity,room_type
第一教学楼,101,60,multimedia
```

13. `offerings.csv`

```csv
semester_code,course_code,section_no,capacity,primary_teacher_employee_no,primary_teacher_id,usual_weight_percent,exam_weight_percent,min_students,exam_type,remark
2026-2027-1,CS101,01,60,T0001,,40,60,10,闭卷考试,示例教学班
```

14. `offering_teachers.csv`

```csv
semester_code,course_code,section_no,teacher_employee_no,teacher_id,teaching_role,workload_hours,is_primary
2026-2027-1,CS101,01,T0002,,assistant,16,false
```

15. `schedules.csv`

```csv
semester_code,course_code,section_no,building,room_number,weekday,start_period,end_period,start_week,end_week,schedule_type
2026-2027-1,CS101,01,第一教学楼,101,1,1,2,1,16,lecture
```

## 五、常见报错与处理

| 提示 | 常见原因 | 处理方式 |
| --- | --- | --- |
| `CSV 缺少必填列: ...` | 表头被改名、删除，或 Excel 另存后列名带了非法字符 | 重新下载模板，只填数据不改表头 |
| `CSV 文件读取失败` / 文件无法读取 | 文件不是 UTF-8、不是逗号分隔，或包含无法解码的字符 | 另存为「CSV UTF-8（逗号分隔）」后重新上传 |
| `找不到对应人员` | 人员还没导入；姓名、邮箱或证件号写错；同名多人被迫报歧义 | 先导入 `persons`；优先填唯一的 `person_id_number`/`person_email`，或者已有人员的 `person_id` |
| `人员姓名对应多条记录`、`邮箱对应多条人员记录` | 数据库中有重名/重复邮箱 | 改填身份证号或 `person_id`，不要只按姓名/邮箱引用 |
| `找不到对应学院` / `找不到对应专业` / `教师不存在` | 前置数据集未导入或编码写错 | 按推荐顺序先导入前置数据集，核对编码大小写 |
| `该人员已有账号` / `用户名已被使用` | 重复导入同一账号或同一人员 | 默认跳过即可；若需要改密码/角色，请到账号管理页面操作，CSV 不会更新已有记录 |
| `新账号必须提供 password` | 模板没有填口令（或导出的账号 CSV 不含口令） | 在 `password` 列填写 8–128 位且同时含字母和数字的初始口令 |
| `口令必须包含字母` / `口令必须包含数字` | 口令强度不符合要求 | 两个条件都满足；长度至少 8 位 |
| `预计毕业年份与入学年份/学制不匹配` | `expected_graduation_year` 不等于「年级 + 专业学制」，或 `grade_year` 超出范围 | 留空自动计算，或改成 `grade_year + duration_years` |
| `学分必须大于 0` / `学分不能超过 30` / `学时必须在 1-2000 之间` | 数值超出范围或不是数字 | 修改为合法数字；不要写「4学分」「64学时」 |
| `结束日期不能早于开始日期` / 选课或成绩录入日期不合法 | 日期顺序或成对规则不满足 | 检查学期日期：选课和成绩录入的开始/结束必须成对填写，先后顺序和学年边界要合法 |
| `平时成绩与考试成绩权重之和必须为 100` | 只改了一个权重，另一个仍是默认值；或两者相加不是 100 | 两项同时填写，使其总和为 100 |
| `最低开班人数必须在 0 与容量之间` | `min_students` 大于 `capacity` 或为负数 | 设为 0 到容量之间的整数 |
| `该排课时间已存在`、`排课时间冲突`、`教师在该时间段已有授课安排` | 同一教学班同一时间重复排课，或同一教室/同一教师该时段已有其他排课 | 调整 `weekday`、节次、周次或教室；不要重复导入同一排课 |
| `课程不能以自身作为先修课程` | `course_code` 与 `prerequisite_course_code` 相同 | 改成两门不同的课程 |
| `教学班不存在` / `课程不存在` | 排课或聘任引用的教学班尚未导入，或编码/班号不一致 | 先导入 `offerings`，并让 `semester_code + course_code + section_no` 完全一致（注意 `01` 与 `1`） |
| 导入部分成功，想知道下一步 | 错误行不会回滚成功的行 | 修正错误行后重新导入整份文件；已成功的行在 `skip_existing` 模式下会自动跳过。也可以只保留错误行后再导入 |

## 六、小贴士

- 拿不准某个非必填列时，可以整列留空；不要填 `无`、`NULL`、`—` 之类占位符，它们会被当成普通文本。
- 编码类字段一旦在其他地方被引用，不要随意修改大小写或拼写。
- 一旦某行导入成功，重新导入不会更新它的任何字段（包括姓名、名称、状态）。要修改请用对应业务页面。
- 大数据量时请按数据集拆分文件，单次上传默认受后端请求体上限限制（默认约 1 MB，可在后端启动参数 `--max-body-bytes` 调整）。
- 更多接口级说明见 [CSV 批量导入导出](csv-import-export.md)。
