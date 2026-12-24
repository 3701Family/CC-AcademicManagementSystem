# 前端路由与权限总表

> 本表依据 `frontend/js/routes.js`（v1.1.1，70 条）整理；如果修改了路由元数据，请同步本表。**真正的授权以后端校验为准**，这里列的是前端 `Guard` 的导航条件与 `session.canAccess` 的过滤结果。

## 阅读说明

- `layout: "auth"`：全屏认证页；`layout: "full"`：全屏状态/错误页；`layout: "shell"`：应用主壳内的页面。
- `auth` 布局：`login` / `register` 已登录会被守卫送回 `dashboard`；`setup` 任何访问都可进入，但初始化控件只在 pywebview 桌面桥存在时可用。
- `service` / `forbidden` / `not-found` / `setup` 不受登录限制（`Guard.check` 直接允许）。
- `role ∈ {...}`：`session.hasAnyRole`（任一角色即可）；`必须有 ...`：`permissions` 全部满足；`任意一个`：`anyPermissions` 满足其一；未列条件时只需已登录。
- `session.hasPermission` 对 `admin` 角色和 `admin.all` 权限有其他权限的“全放行”效果；上表列的是路由自身条件。
- 路由的 `public` / `requiresAuth` / `readOnly` / `needsSemester` 是说明性元数据，**`Guard` 并未直接依据它们判断**；写入禁用由 `data-write` 全局拦截实现，学期空态由各页面处理。
- `component` 是 `page-loader.js` 的 key；`admin-report-*` 使用同一报表模块的 `renderAdmin` 导出，`full-*` 三个路由共用 `full-states.js`。

## 公开、认证与工作台

| 路由名 | Hash 路径 | 页面标题 | layout | 组件 key | 前端守卫条件 |
| --- | --- | --- | --- | --- | --- |
| `login` | `/login` | 登录 | auth | `auth-login` | 未登录可访问；已登录 → `dashboard` |
| `register` | `/register` | 注册申请 | auth | `auth-register` | 未登录可访问；已登录 → `dashboard` |
| `setup` | `/setup` | 首次初始化 | auth | `auth-setup` | 公开（不受登录限制） |
| `service` | `/service` | 服务状态 | full | `full-service` | 公开（不受登录限制） |
| `forbidden` | `/forbidden` | 无权访问 | full | `full-forbidden` | 公开（不受登录限制） |
| `not-found` | `/not-found` | 页面不存在 | full | `full-not-found` | 公开（不受登录限制） |
| `profile` | `/profile` | 个人中心 | shell | `profile` | 任意已登录账号 |
| `dashboard` | `/dashboard` | 工作台 | shell | `dashboard` | 任意已登录账号 |

## 学生端（role = `student`）

| 路由名 | Hash 路径 | 页面标题 | 组件 key | 守卫条件 |
| --- | --- | --- | --- | --- |
| `student.available-courses` | `/student/available-courses` | 可选课程 | `student-available-courses` | role = student |
| `student.selected-courses` | `/student/selected-courses` | 已选课程 | `student-selected-courses` | role = student |
| `student.timetable` | `/student/timetable` | 我的课表 | `student-timetable` | role = student |
| `student.grades` | `/student/grades` | 我的成绩 | `student-grades` | role = student |
| `student.evaluation` | `/student/evaluation` | 课程评价 | `student-evaluation` | role = student |
| `student.classroom-reservations` | `/student/classroom-reservations` | 教室预约 | `classroom-reservations` | role = student |

## 教师端（role = `teacher`）

| 路由名 | Hash 路径 | 页面标题 | 组件 key | 守卫条件 |
| --- | --- | --- | --- | --- |
| `teacher.offerings` | `/teacher/offerings` | 我的教学班 | `teacher-offerings` | role = teacher |
| `teacher.offering` | `/teacher/offerings/:offeringId` | 教学班详情 | `teacher-offering` | role = teacher |
| `teacher.timetable` | `/teacher/timetable` | 我的课表 | `teacher-timetable` | role = teacher |
| `teacher.classroom-reservations` | `/teacher/classroom-reservations` | 教室预约 | `classroom-reservations` | role = teacher |

## 辅导员端（role = `counselor`）

| 路由名 | Hash 路径 | 页面标题 | 组件 key | 守卫条件 |
| --- | --- | --- | --- | --- |
| `counselor.classes` | `/counselor/classes` | 负责班级 | `counselor-classes` | role = counselor |
| `counselor.class` | `/counselor/classes/:classId` | 班级详情 | `counselor-class` | role = counselor |
| `counselor.classroom-reservations` | `/counselor/classroom-reservations` | 教室预约 | `classroom-reservations` | role = counselor |

## 管理中心（管理页）

| 路由名 | Hash 路径 | 页面标题 | 组件 key | 权限（全部） |
| --- | --- | --- | --- | --- |
| `admin.colleges` | `/admin/colleges` | 学院管理 | `admin-colleges` | `org.college.manage` |
| `admin.majors` | `/admin/majors` | 专业管理 | `admin-majors` | `org.major.manage` |
| `admin.classes` | `/admin/classes` | 班级管理 | `admin-classes` | `org.class.manage` |
| `admin.persons` | `/admin/persons` | 人员档案 | `admin-persons` | `identity.person.manage` |
| `admin.students` | `/admin/students` | 学生管理 | `admin-students` | `org.student.manage` |
| `admin.student-detail` | `/admin/students/:studentId` | 学生详情 | `admin-student-detail` | `org.student.manage` |
| `admin.teachers` | `/admin/teachers` | 教师管理 | `admin-teachers` | `org.teacher.manage` |
| `admin.counselors` | `/admin/counselors` | 辅导员管理 | `admin-counselors` | `org.counselor.manage` + `org.class.manage` |
| `admin.courses` | `/admin/courses` | 课程与先修 | `admin-courses` | `teaching.course.manage` + `org.college.manage` |
| `admin.classrooms` | `/admin/classrooms` | 教室管理 | `admin-classrooms` | `teaching.classroom.manage` |
| `admin.classroom-reservations` | `/admin/classroom-reservations` | 教室预约审核 | `admin-classroom-reservations` | `teaching.classroom.manage` |
| `admin.offerings` | `/admin/offerings` | 开课教学班 | `admin-offerings` | `teaching.offering.manage` + `teaching.course.manage` + `teaching.semester.manage` + `org.teacher.manage` |
| `admin.offering-detail` | `/admin/offerings/:offeringId` | 教学班详情 | `admin-offering-detail` | `teaching.offering.manage` |
| `admin.schedules` | `/admin/schedules` | 排课管理 | `admin-schedules` | `teaching.schedule.manage` + `teaching.offering.manage` + `teaching.classroom.manage` |
| `admin.offering-teachers` | `/admin/offering-teachers` | 教学班聘任 | `admin-offering-teachers` | `teaching.offering_teacher.manage` + `teaching.offering.manage` + `org.teacher.manage` |
| `admin.class-course-assignments` | `/admin/class-course-assignments` | 行政班课程分配 | `admin-class-course-assignments` | `teaching.offering.manage` |
| `admin.semesters` | `/admin/semesters` | 学期管理 | `admin-semesters` | `teaching.semester.manage` |
| `admin.grade-release` | `/admin/grade-release` | 成绩发布 | `admin-grade-release` | `academic.grade.lock` + `academic.grade.publish` + `teaching.offering.manage` |
| `admin.registrations` | `/admin/registrations` | 注册申请审核 | `admin-registrations` | `identity.request.review` |
| `admin.role-requests` | `/admin/role-requests` | 角色申请审核 | `admin-role-requests` | `identity.request.review` |
| `admin.accounts` | `/admin/accounts` | 账号管理 | `admin-accounts` | `identity.account.manage` + `identity.role.manage` |
| `admin.roles` | `/admin/roles` | 角色权限 | `admin-roles` | `identity.role.manage` |
| `admin.grade-changes` | `/admin/grade-changes` | 成绩修改审核 | `admin-grade-changes` | `academic.grade.review` |
| `admin.audit` | `/admin/audit` | 操作审计 | `admin-audit` | `identity.audit.read` |
| `admin.csv-transfer` | `/admin/csv` | CSV 导入导出 | `admin-csv-transfer` | `admin.all` |

## 报表中心与管理员报表别名

| 路由名 | Hash 路径 | 页面标题 | 组件 key | 权限（全部） |
| --- | --- | --- | --- | --- |
| `reporting.overview` | `/reporting` | 报表总览 | `reporting-overview` | `reporting.view` |
| `reporting.enrollment` | `/reporting/enrollment` | 选课报表 | `reporting-enrollment` | `reporting.view` |
| `reporting.saturation` | `/reporting/course-saturation` | 课程饱和度 | `reporting-saturation` | `reporting.view` |
| `reporting.teaching` | `/reporting/teacher-teaching` | 教师授课报表 | `reporting-teaching` | `reporting.view` |
| `reporting.workload` | `/reporting/teacher-workload` | 教师工作量 | `reporting-workload` | `reporting.view` |
| `reporting.rooms` | `/reporting/room-utilization` | 教室占用统计 | `reporting-rooms` | `reporting.view` |
| `reporting.top` | `/reporting/top-courses` | Top N 课程 | `reporting-top-courses` | `reporting.view` |
| `reporting.exports` | `/reporting/export-tasks` | 导出任务 | `reporting-exports` | `reporting.view` |
| `admin.reports.enrollment` | `/admin/reports/enrollment` | 选课报表 | `admin-report-enrollment` | `reporting.view` |
| `admin.reports.saturation` | `/admin/reports/saturation` | 课程饱和度 | `admin-report-saturation` | `reporting.view` |
| `admin.reports.teaching` | `/admin/reports/teaching` | 教师授课 | `admin-report-teaching` | `reporting.view` |
| `admin.reports.workload` | `/admin/reports/workload` | 教师工作量 | `admin-report-workload` | `reporting.view` |
| `admin.reports.rooms` | `/admin/reports/rooms` | 教室占用 | `admin-report-rooms` | `reporting.view` |
| `admin.reports.top` | `/admin/reports/top` | Top N 课程 | `admin-report-top` | `reporting.view` |
| `admin.reports.exports` | `/admin/reports/exports` | 报表导出 | `admin-report-exports` | `reporting.view` |

## 系统运维

| 路由名 | Hash 路径 | 页面标题 | 组件 key | 权限 / 角色 |
| --- | --- | --- | --- | --- |
| `system.status` | `/system/status` | 系统状态 | `system-status` | `system.health.view` |
| `system.configs` | `/system/configs` | 配置字典 | `system-configs` | `system.config.manage` |
| `system.ai-service` | `/system/ai-service` | AI 服务配置 | `system-ai-service` | `system.config.manage` |
| `system.thresholds` | `/system/thresholds` | 规则阈值 | `system-thresholds` | `system.config.manage` |
| `system.backups` | `/system/backups` | 备份管理 | `system-backups` | `system.backup.manage`；且 role ∈ {admin} |
| `system.cleanup` | `/system/cleanup` | 数据清理 | `system-cleanup` | `system.cleanup.manage` |
| `system.exports` | `/system/export-tasks` | 导出任务 | `system-exports` | `system.export.manage` |
| `system.cleanup-batches` | `/system/cleanup-batches` | 清理批次 | `system-cleanup-batches` | `system.cleanup.manage` |

## 个人、任务与工作台

| 路由名 | Hash 路径 | 页面标题 | 组件 key | 守卫条件 |
| --- | --- | --- | --- | --- |
| `profile` | `/profile` | 个人中心 | `profile` | 任意已登录账号 |
| `tasks` | `/tasks` | 任务中心 | `tasks` | 任意一个：`system.export.manage` / `system.backup.manage` / `system.cleanup.manage` / `system.health.view` |
| `dashboard` | `/dashboard` | 工作台 | `dashboard` | 任意已登录账号 |

## 父子路由（PageStack 虚父节点）

- `teacher.offering`（`/teacher/offerings/:offeringId`）→ 父路由 `teacher.offerings`（`/teacher/offerings`）。直接打开子路由时 `PageStack.hydrate` 会把工作台与该父页面作为虚拟节点加入栈，返回可回到父列表。
- `counselor.class`（`/counselor/classes/:classId`）→ 父路由 `counselor.classes`（`/counselor/classes`）。直接打开子路由时 `PageStack.hydrate` 会把工作台与该父页面作为虚拟节点加入栈，返回可回到父列表。
- `admin.student-detail`（`/admin/students/:studentId`）→ 父路由 `admin.students`（`/admin/students`）。直接打开子路由时 `PageStack.hydrate` 会把工作台与该父页面作为虚拟节点加入栈，返回可回到父列表。
- `admin.offering-detail`（`/admin/offerings/:offeringId`）→ 父路由 `admin.offerings`（`/admin/offerings`）。直接打开子路由时 `PageStack.hydrate` 会把工作台与该父页面作为虚拟节点加入栈，返回可回到父列表。

## 常被弄混的点

- `/reporting/*` 与 `/admin/reports/*` 是同一个报表模块的两套别名；前者用 `reporting` facade，后者用 `admin` facade。两者的权限都是 `reporting.view`。
- `reporting.exports` / `admin.reports.exports` 的 `facade` 都是 `system`；`export-tasks.js` 直接调 `system.list_export_tasks`，该后端接口还要求 `system.export.manage`。只授予了 `reporting.view` 的角色能进页面但请求会 403；这属于现存守卫/接口权限差异，修改权限或路由前先和测试确认。
- `system.backups` 同时有角色与权限限制：必须 `admin` 角色且拥有 `system.backup.manage`（`Guard` 会检查两组）。
- `tasks` 的四个权限是 `anyPermissions`（任一即可）；`profile` / `dashboard` 只需登录。
- `admin.csv-transfer` 需 `admin.all`；`admin` 角色在 `session.hasPermission` 中自动通过所有权限检查。
- `admin.student-detail`、`admin.offering-detail`、`teacher.offering`、`counselor.class` 为参数路由，使用 `:studentId / :offeringId / :offeringId / :classId`；缺少参数时 `Router.build` 抛错，不应手拼 URL。

> 维护方式：先改 `frontend/js/routes.js`，再按 README 的“文档维护约定”更新本表；不要只改这里的表。
