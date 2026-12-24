# 前端模块清单

按文件列出每个模块的职责、对外接口与关联点。路径均相对于 `frontend/`，桌面模块注明 `desktop/`。路由的具体权限条件见 [路由与权限总表](frontend-route-map.md)。

## 1. 入口与元数据

| 文件 | 职责 |
| --- | --- |
| `index.html` | 唯一样式/脚本入口。加载 6 个 CSS；`#app`（含启动屏）、`#overlay-root`、`#toast-root`；先加载 `js/config.js`，再以 `type="module"` 加载 `js/app.js`。不需要再加载其它 JS。 |
| `js/config.js` | 浏览器模式的默认 `window.__ACADEMIC_CONFIG__`：`apiBaseUrl=http://127.0.0.1:8080`、`mode="browser"`、`bootstrapRequired=false`、默认偏好。**桌面运行时不读这个文件内容**：静态服务器拦截 `/js/config.js` 并现场生成覆盖。 |
| `js/app.js` | `AcademicApp` 类 + 单例 `window.academicApp`。负责：配置、启动、健康探测、会话恢复/登录完成/退出/401、当前学期切换、导航与 PageStack、页面渲染/并发 token、错误页、主题/密度、维护状态、任务中心实例、全局写操作拦截。约 740 行，是最大的协调模块。 |
| `js/routes.js` | 70 条路由元数据 + `routeByName`。字段含义与 70 条路由列表见 [路由权限总表](frontend-route-map.md)。 |
| `js/menu.js` | `getMenu(session)` 返回 `sections: [{title, items, groups}]`；按角色/权限、路由可访问性过滤。侧栏的唯一数据源。 |
| `js/page-loader.js` | `loaders`：67 个 component → `import()` 的显式映射（`classroom-reservations` 一个 loader 服务三条角色路由）；`exportByComponent` 把特殊组件指向非 `render` 导出（full-state 三页、admin-report-* 六页）；`loadPage(route)` 返回 render 函数。 |

## 2. 核心基础设施 `js/core/`（15 个）

| 文件 | 导出 / 关键行为 |
| --- | --- |
| `api-client.js` | `ApiClient`；`get(path)`（仅 GET health/routes）、`health()`、`routes()`、`call(facade,method,payload,options)`、`read(facade,method,payload,{ttlMs,force})`、`csvDownload(dataset,{template,timeoutMs})`、`csvUpload(dataset,content,{mode,timeoutMs})`、`csvUploadArchive(archive,{mode,timeoutMs})`；公开方法/幂等方法/读方法名单；成功清缓存、Unauthorized 回调。见[架构文档](frontend-architecture.md#api-layer)。 |
| `cache.js` | `QueryCache` 单例 `cache`；稳定键 `facade.method:<stable stringify payload>`；`get/set(ttl)/clear/invalidatePrefix/invalidateFacade`；默认 TTL 15s/20s。 |
| `catalog.js` | `CatalogStore`（`api` + `session`）；`load({force})` 请求 `GET /api/routes`；`supports/count/facadeCounts/listOperations`。当前只是诊断/能力元数据，页面没有用它替代路由权限。`app.catalog` 单例。 |
| `desktop.js` | `desktopApi()` 取 `globalThis.pywebview?.api`；`isCombinedDesktop()`；`saveTextFile({filename,content,mime,fileTypes})`（原生或 Blob）；`revealLocalFile(path)`。 |
| `dom.js` | `SafeHtml`/`html`/`raw`/`renderHtml`/`escapeHtml`；`el`/`qs`/`qsa`/`on`（事件委托）/`debounce`/`uid`/`nextFrame`/`scrollIntoViewIfNeeded`。 |
| `error-mapper.js` | `ApiError` 类（`isValidation`/`retryable` getters）；`kindForStatus(status,code)`；`mapError(error)` 返回中文标题/消息/hint/详情；`detailEntries`。 |
| `events.js` | `EventBus` 单例 `events`；`on/once/off/emit`；`EVENTS` 常量（SESSION_CHANGED/PERMISSION_CHANGED/SEMESTER_CHANGED/HEALTH_CHANGED/DATA_INVALIDATED/TASK_UPDATED/THEME_CHANGED）。 |
| `formatter.js` | 纯格式化函数：`safeText, formatDate, formatDateTime, formatScore, formatNumber, formatPercent`（后端比率 0–1 → 百分比）, `formatBytes, statusLabel, statusTone, roleLabel, genderLabel, semesterLabel, weekdayLabel, periodLabel, optionLabel, truncate`。中文状态/角色映射都在此文件。 |
| `guard.js` | `Guard`：`defaultRouteName(session)`（登录 dashboard 否则 login）、`isPublicRouteName`、`check(route,session)`（返回 `{allowed,redirect,reason,missing}`）、`canWrite(healthState)`。路由守卫逻辑见架构文档。 |
| `idempotency.js` | `IdempotencyVault`：`supported(facade,method)`、`keyFor(facade,method,scope)`、`clear(...)`、`clearAll()`；`KEYED`/`createIdempotencyKey` 导出。**与 ApiClient 的幂等白名单必须同步**。 |
| `overlay.js` | `openOverlay({...})` 返回 `{layer,element,close}`；叠加层栈、焦点陷阱、Escape 仅关最上层、backdrop 点击、焦点恢复；`hasOpenOverlay`、`closeAllOverlays(reason)`。根挂载点 `#overlay-root`。 |
| `page-stack.js` | `PageStack`：最大深度 10，`createNode/reset/replace/push/pop/hydrate/findBy/clear`；node 字段与假根逻辑见架构文档。 |
| `router.js` | `Router`：`match(hash)`、`build(name,params,query)`、`push/replace/replaceHash/back/start/stop/onChange`；`normalizePath` 导出。Hash-only，监听 popstate/hashchange 去重。 |
| `session.js` | `SessionStore` 单例 `session`：token/user/semester/health/catalog 私有字段 + getters；`setLogin,setUser,setPermissions,setSemester,setHealth,setCatalog,hasRole,hasAnyRole,hasPermission,hasAnyPermission,canAccess,clear`；`primaryRole`、`displayName`。sessionStorage 持久化。 |
| `task-center.js` | `taskPermissions(session)`、`loadTaskCenterData(app)`、`renderTaskSections(data)`、`TaskCenter` 类；全局任务抽屉 open/toggle/refresh/close，15s 轮询、事件订阅；数据来自 system 扇出。 |

<a id="components"></a>

## 3. 共享界面壳 `js/components/`

| 文件 | 导出 / 职责 |
| --- | --- |
| `app-shell.js` | `createAppShell(app)`：拼装侧栏/顶栏/维护横幅/页面滚动区 `#page-scroll`、`#page-content`；返回 `{element, sidebar, topbar, pageScroll, pageContent, update,destroy,...}`。监听维护横幅按钮 → 备份页或 refreshHealth；backdrop 关侧栏。 |
| `sidebar.js` | `createSidebar(app)`：品牌头、`data-sidebar-scroll`、底部“本地离线资源 v{app.config.version}”（浏览器模式回退 1.2.0）；用 `getMenu` 渲染；`activeFor` 支持详情页高亮；分组展开状态 localStorage `academic.nav.groups.v1`；点击 `app.navigate(route)`；返回带 `.refresh()` 的 aside。 |
| `topbar.js` | `createTopbar(app)` / `updateTopbar(el,app)`：标题/角色工作空间、当前学期 chip（无权限禁用；`teaching.semester.manage` 可开切换器）、健康 pill、主题/密度/任务中心按钮、用户下拉（个人中心/任务中心/退出）。document click 关闭下拉，`element._cleanup` 供 shell.destroy 调用。 |
| `form-panel.js` | `openFormDialog({title,subtitle,fields,initial,...onSubmit,allowInMaintenance})` → Promise；`formField(label,name,type,extra)` 辅助。字段渲染/校验/收集、字段错误、错误横幅、提交锁、Enter 提交（原生 form submit）。`type:"select"/"checkboxes"` 加 `searchable:true` 会渲染搜索式单选/多选，并在 openOverlay 后 `enhanceSearchableSelects`；选项保留 `keywords`。 |
| `data-table.js` | `renderDataTable({columns,rows,loading,emptyTitle,emptyDescription,rowKey,onRowClick,rowClass,tableClass})` 返回 `.table-wrap`；loading 骨架、空态、列 render、行点击排除按钮/链接/输入等。 |
| `filter-bar.js` | `createFilterBar({fields,values,onSubmit,onReset,actions})` 返回 `{element,getValues,form}`；字段支持 text/search/select/date/number，select 加 `searchable:true` 走搜索式单选；空值不提交；重置清空 native 与 searchable 值后回调。 |
| `searchable-select.js` | v1.1.1 新增（18 个组件中的共享选择器）：`searchableSelectHtml(...)`、`enhanceSearchableSelects(root)`、`getSearchableSelectValue`、`resetSearchableSelects`、`setSearchableSelectValues`、`closeOpenSearchSelectMenu`。搜索式单选/多选；菜单挂 body 固定定位、键盘/ARIA、隐藏 input 兼容 FormData、80 个可见匹配上限。详见架构 §17.2。 |
| `chart-card.js` | `createChartCard({...})` → `{element,setMode,refresh,destroy}`；bar/pie/table 切换、PNG 导出、主题响应、ResizeObserver、ECharts 懒加载、重试、空态。详见架构文档 §11。 |
| `confirm-dialog.js` | `confirmAction({title,message,details,confirmText,cancelText,danger,iconName,requireReason,reasonLabel,allowInMaintenance,...})` → `{reason}` 或 `null`；危险操作二次确认；共用 overlay；默认提交按钮带 `data-write`，`allowInMaintenance` 可豁免。 |
| `detail-drawer.js` | `openDrawer({title,subtitle,body,footer,...})`：详情抽屉（不占 PageStack）；用于只读详情/快速查看。 |
| `error-state.js` | `renderErrorPanel(error,{onRetry,retryLabel,compact,actions})`：错误面板；`compact` 用于内嵌卡片。 |
| `toast.js` | `showToast({type,title,message,duration})`、`toast.success/error/warning/info`、`toast.operation(result,successTitle)`；DOM 追加到 `#toast-root`，自动移除。 |
| `empty-state.js` | `emptyState({title,description,iconName,action,compact})` 空态标题/说明/可选按钮。 |
| `skeleton.js` | `tableSkeleton(cols,rows)`、`dashboardSkeleton()`、`pageSkeleton()` 加载占位。 |
| `status-badge.js` | `badge(text,tone,{noDot})`、`statusBadge(status,label?)`、`roleBadge(role,label?)` 状态颜色映射复用 formatter。 |
| `kpi-card.js` | `kpiCard({label,value,unit,iconName,tone,foot})` 统计卡。 |
| `icon.js` | `icon(name,size,className)`、`hasIcon(name)`；路径表在文件顶部；未知 name 回退 info 图标。 |

## 4. 图表 `js/charts/`

| 文件 | 导出 |
| --- | --- |
| `chart-adapter.js` | `ensureEcharts()`（动态加载本地 ECharts）、`chartPalette()`（CSS 变量 → 色板）、`chartTextColor()`（主题文字/网格/浮层色）、`downloadChartPng(instance,filename)`、`disposeChart(instance)`。 |
| `chart-registry.js` | `buildBarOption(...)`、`buildPieOption(...)`、`buildLineOption(...)`、`buildHeatmapOption(...)`（后两者未被当前 UI 调用，是预留/扩展）。 |

## 5. 页面目录（67 个 JS 文件）

所有页面统一 `export async function render(ctx)`（特殊见下），返回 Element/Node；工具文件 `admin-kit.js`、`report-kit.js`、`timetable-view.js`、`brand.js`、`dashboard.js` 不是路由页面。**页面不自己 `new ApiClient`，都用 `ctx.app.api`。**

### 5.1 认证 / 初始化（`pages/auth/`，4）

| 文件 | 职责 |
| --- | --- |
| `brand.js` | `authBrand({kicker,title,description,features})` 返回左侧品牌宣传面板，登录/注册/初始化共用。 |
| `login.js` | 登录表单；`auth.login({username,password,client_name:"academic-desktop"})`；通过 `app.completeLogin` 拉当前用户/权限/当前学期并跳工作台；错误内联显示并清空密码；注册入口。 |
| `register.js` | 注册申请表单（申请人姓名、期望用户名、密码确认、可选联系方式/邮箱/证件/说明）；`auth.submit_registration`；成功后替换卡片显示申请编号与等待审核提示；不含管理员操作。 |
| `setup.js` | 首次初始化管理员：`window.pywebview.api.initialize_admin(username,password,full_name)`；仅 pywebview 桌面可用；密码确认；“has desktop bridge”判断；成功后设 `bootstrapRequired=false` 并 replace 到 login。**不调用 HTTP API**。 |

### 5.2 工作台（`pages/dashboard/`，5）

| 文件 | 职责 |
| --- | --- |
| `dashboard.js` | 根据 `session.primaryRole` 懒加载 `admin/student/teacher/counselor` 的 `render`；若模块加载失败（非 ApiError）使用通用欢迎卡 fallback。主角色优先级见 session。 |
| `admin.js` | 管理总览：并行拉取学生/教师/课程/开课/账号/组织/审批/审计计数与报表；KPI（在册学生、在岗教师、在库课程、待办审批）；待办入口（注册/角色/成绩修改）；快捷分组；管理操作日志；课程饱和度 Top 8 图表（bar/table）；部分失败提示。 |
| `student.js` | 学生首页：`profile, selected_courses, grades, timetable, available_courses`；今日课程、已选学分、平均分、及格率、最近成绩、快捷入口；数据部分失败时保留已成功部分；平均分/及格率仅基于已出分课程。 |
| `teacher.js` | 教师首页：当前学期教学班、Timetable、每班名单/成绩统计（`Promise.allSettled` 容错）；KPI 教学班数、在授学生、待处理成绩、已出分教学班；今日课程、教学班概览、平均分图表。 |
| `counselor.js` | 辅导员首页：负责班级、班级报表/预警/奖学金候选聚合；KPI 与预警/候选排行提醒；可下钻班级对应 tab 或学生；负责班级平均分图表。 |

### 5.3 学生端（`pages/student/`，5）

| 文件 | 路由 | 主要行为 |
| --- | --- | --- |
| `available-courses.js` | `student.available-courses` `/student/available-courses` | 当前学期开放可选教学班；筛选/分页；详情抽屉展示容量、成绩权重；确认选课 `student.enroll`（带幂等 key，scope 含 offering/student）；满员/非 open 禁用；成功后刷新并提示。 |
| `selected-courses.js` | `student.selected-courses` | 已选/历史选课；按状态过滤，详情抽屉展示成绩分量、选课/退课时间及原因；在读可选课可退（填写原因）调用 `student.drop`（幂等）；**确认弹窗**后提交；刷新。 |
| `timetable.js` | `student.timetable` | `student.timetable` 返回排课条目；用 `renderTimetableView` 周/列表切换；点击看详情抽屉；视图选择保存到 `ctx.node.state.timetableView`；刷新含 force。 |
| `grades.js` | `student.grades` | 按学期/关键词/状态筛选的成绩表；KPI 基于当前页数据；详情抽屉（平时/期末/总评/绩点/状态）；成绩发布前教师成绩不可见（由后端控制）。 |
| `evaluation.js` | `student.evaluation` | 可评价课程来自 `student.selected_courses` 中在读/已完成；评价弹窗三项 1–5 分 + 文字 + 匿名；`student.evaluate`；同会话已提交的课显示已评价、不再重复提交；是否开放/重复提交规则由后端决定。 |

### 5.4 教师端（`pages/teacher/`，3）

| 文件 | 路由 | 主要行为 |
| --- | --- | --- |
| `offerings.js` | `teacher.offerings` | 我的教学班列表；关键词/开课状态筛选、分页；行点击进入 `teacher.offering`；显示学期、状态、人数/容量、学分、成绩构成。 |
| `offering.js` | `teacher.offering/:offeringId` | 教师教学班详情（最大页面之一）：四 tab（`ctx.query.tab` 与 `node.state.offeringTab`）——学生名单（`teacher.roster`，详情抽屉）、成绩录入（逐人平时/期末；`teacher.enter_grades` 幂等；提交 `teacher.submit_grades` 幂等；状态不允许时只读提示）、成绩统计（`teacher.grade_statistics` + ChartCard，可点下钻）、成绩修改申请（`teacher.request_grade_change` 幂等）。`tabToken` 丢弃过期 tab 异步结果；`onCleanup` 清状态和 destroy chart。 |
| `timetable.js` | `teacher.timetable` | `teacher.timetable` → `renderTimetableView` 周/列表；点击条目看抽屉；刷新 force。 |

### 5.5 辅导员端（`pages/counselor/`，2）

| 文件 | 路由 | 主要行为 |
| --- | --- | --- |
| `classes.js` | `counselor.classes` | 负责班级列表（`counselor.list_classes`），关键词/状态筛选与分页；点击进入班级详情；无权限/空态说明由教务分配。 |
| `class.js` | `counselor.class/:classId` | 班级详情 5 tab（query.tab / node.state）：班级学生（`counselor.list_class_students`，详情抽屉）、成绩统计（`counselor.class_grade_statistics`，ChartCard，班内分数段 bar/pie/table）、学业预警（`counselor.warning_students`，预警等级/原因抽屉）、奖学金候选（`counselor.scholarship_candidates`，候选条件抽屉，**导出 CSV 为客户端 `downloadCsv` Blob/桌面共用保存？实际使用 `downloadCsv` 自己拼**）、班级报表（`counselor.class_report`，多指标）。有 `ctx.onCleanup` 销毁图表。 |

辅导员班级页的奖学金候选导出是**纯客户端导出当前名单**：页面内 `csvCell`/`downloadCsv` 用当前页加载的候选行拼接 CSV，再交给 `saveTextFile`（桌面原生保存/浏览器 Blob），不是后端 `export_report` 任务，也没有对应的 CSV 导入。

### 5.6 管理中心（`pages/admin/`，26 = 25 页面 + 工具）

基础列表页的 `renderAdminList` 配置通常提供：`title/description/listMethod/idKey/filters/columns/rowKey/rowClick/rowActions/create/empty...`。`filter` 和 `create` 的字段共用 `textField/selectField/numberField`。下面“写入”按钮的标记 `data-write` 由表单默认加；不是所有页面都显式写。

| 文件 | 路由 | 主要职责 / API |
| --- | --- | --- |
| `admin-kit.js` | 非路由工具 | `renderAdminList(config)` 管理列表框架（筛选、分页、URL query、骨架、错误重试、新建弹窗、行/头部 action、`ctx.refresh`）；`fetchAdminOptions(ctx,kind)` 选项来源（colleges、majors、classes、persons、teachers、counselors、students、courses、classrooms、offerings、semesters、accounts、roles、permissions），options 追加 `keywords`（名称/编码等，供搜索）；`fetchAllAdmin`（默认最多 10 页×200）；`filterPayload`；`textField/selectField/numberField/actionButton`。详见 [维护指南](frontend-work-guide.md#admin-list)。 |
| `colleges.js` | `admin.colleges` | 学院列表/筛选/新建 `create_college`。 |
| `majors.js` | `admin.majors` | 专业列表/新建 `create_major`；学院下拉。 |
| `classes.js` | `admin.classes` | 班级列表/筛选/新建 `create_class`；`get_class` 详情抽屉（学院/专业/年级/预计毕业/辅导员）。 |
| `persons.js` | `admin.persons` | 人员列表/筛选/新建 `create_person`；`get_person` 详情；编辑 `update_person`（姓名/性别/出生日期/电话/邮箱/证件号）。 |
| `students.js` | `admin.students` | 学生列表/筛选/新建 `create_student`（人员、学号、专业、入学年份、初始班级、学籍状态）；点击进入详情。 |
| `student-detail.js` | `admin.student-detail` | 学生综合档案：`get_student_profile` + `get_student_affiliation` + 班级归属记录；`update_student_status`（按状态迁移表生成可选项+必填原因）；`change_student_class`（仅同专业、active、非当前班级）；`get_class` 下拉。 |
| `teachers.js` | `admin.teachers` | 教师列表/按状态、关键词或 `college_id` 搜索式筛选/新建 `create_teacher`；列表显示 `college_name`（兼容回退 `department`），表单提交外键 `college_id`（不再写 department 自由文本），人员与学院均为搜索式下拉。 |
| `counselors.js` | `admin.counselors` | 辅导员列表/筛选/新建 `create_counselor`；分配班级（选班级+原因，`assign_counselor`）；查看班级带班关系（`list_counselor_assignments`）。 |
| `courses.js` | `admin.courses` | 课程列表/筛选/新建 `create_course`；`get_course` 详情；先修关系查询 `list_prerequisites` + 新增 `add_prerequisite`（选择先修课程与最低成绩）。 |
| `classrooms.js` | `admin.classrooms` | 教室列表/筛选/新建 `create_classroom`。 |
| `classroom-reservations.js` | `admin.classroom-reservations` | 教室预约审核：`list_classroom_reservations`、`review_classroom_reservation`；状态/教室/日期/编号筛选；行点击只读详情；`pending` 行行操作“批准/驳回”打开带备注的 `openFormDialog`（备注 ≤200），成功 `reload(true)`。需 `teaching.classroom.manage`。详见架构 §16.2。 |
| `offerings.js` | `admin.offerings` | 教学班列表/筛选/新建 `create_offering`（学期/课程/班号/容量/主讲教师/权重/最少人数/考核方式/备注）。 |
| `offering-detail.js` | `admin.offering-detail` | `get_offering` + `get_offering_detail`；教师聘任/排课概要；`update_offering_status`（按状态迁移表）；跳聘任管理。 |
| `offering-teachers.js` | `admin.offering-teachers` | 教学班选择→`list_offering_teachers`；聘任弹窗（教师、角色、工作量、是否主讲）`assign_offering_teacher`；同一教师重复聘任由后端更新；主讲必要提示。 |
| `class-course-assignments.js` | `admin.class-course-assignments` | 行政班课程分配：`list_class_course_assignments` 过滤 class/offering/semester；头部“分配课程”弹窗选 class + 多选 `offering_ids`；`assign_class_courses` 结果抽屉显示每个教学班的 assigned/existing 与新增/已选/跳过统计，成功后 reload。需 `teaching.offering.manage`；详见架构 §16.3。 |
| `schedules.js` | `admin.schedules` | 按教学班列课程表（`list_schedules`）、新增排课 `create_schedule`；按教室查看课表 `classroom_timetable` 并复用 `timetable-view`。 |
| `semesters.js` | `admin.semesters` | 当前学期摘要 + 学期列表；新建 `create_semester`（日期窗口）；状态变更 `update_semester_status`（状态机 targets）；设为当前 `set_current_semester`（成功后 app 全局切换逻辑）；`get_semester`/`get_current_semester`/`list_semesters`。 |
| `grade-release.js` | `admin.grade-release` | 当前学期教学班及成绩状态；锁定 `lock_grades` / 发布 `publish_grades`；二次确认；使用幂等 key；结果 toast/刷新；仅用于教务最终操作。 |
| `registrations.js` | `admin.registrations` | 注册申请列表/筛选；通过/驳回 `review_registration`；通过/驳回有确认/备注表单；幂等 key。 |
| `role-requests.js` | `admin.role-requests` | 角色申请列表/筛选；通过/驳回 `review_role_request`；幂等 key。 |
| `accounts.js` | `admin.accounts` | 账号列表/筛选；新建 `create_account`（人员+用户名+初始密码+角色）；行操作查看权限 `get_account_access`、管理角色（`grant_role`/`revoke_role`）、重置密码 `reset_password`、启停 `set_account_status`。 |
| `roles.js` | `admin.roles` | `list_roles`、`list_permissions`；新建角色 `create_role`；角色权限管理 `grant_permission`/`revoke_permission`（选授予/撤销 + 权限，敏感操作说明）。 |
| `grade-changes.js` | `admin.grade-changes` | 成绩修改申请列表/按状态筛选；详情抽屉显示旧/新成绩、原因、审核信息；通过（可填备注）`review_grade_change`、驳回（确认弹窗）；幂等 key。 |
| `audit.js` | `admin.audit` | 操作审计只读列表/筛选/分页；`list_audit`；显示操作人/动作/对象/时间等。 |
| `csv-transfer.js` | `admin.csv-transfer` | CSV 导入导出页面（15 类基础数据；逐数据集文件/粘贴 + 新版 ZIP 批量导入卡片）；详见下文 §5.9。 |
| `admin-kit.js` | 工具 | 见首行；`__refresh` 头部刷新按钮、列表请求、分页、新建弹窗等所有管理列表共享。 |

### 5.7 报表中心（`pages/reporting/`，9 = 8 页面 + 工具）

路由在 `/reporting/*`（`reporting` facade）和 `/admin/reports/*`（`admin` facade）各有一套别名，访问权限相同 `reporting.view`。模块导出 `render` 与 `renderAdmin`（同一个 config 换 facade）；`page-loader` 对 `admin-report-*` 使用 `renderAdmin`。`reporting.exports` / `admin.reports.exports` 共用 `export-tasks.js`，两路由的 `facade` 都是 `system`，页面调 `system.list_export_tasks`。**权限注意**：这两条路由守卫只要求 `reporting.view`，但 `system.list_export_tasks` 在后端还要求 `system.export.manage`；如果角色没有 `system.export.manage`，页面会显示错误面板。维护角色时应把两个权限一起授予，或另行调整路由守卫/页面请求（当前未改）。**另外这两套路由是历史双入口，不是两份代码。**

| 文件 | 方法（facade 由 config 决定）/ 内容 |
| --- | --- |
| `report-kit.js` | 工具：`getReportContext(ctx)`（当前学期 + 可选学期/学院/教师下拉；按管理权限决定是否可加载）；`semesterFilter/collegeFilter/teacherFilter`；`openReportRecord`；`renderReportPage(ctx,config)`（筛选→查询→KPI→图表/表格→详情抽屉→分页→导出）；重导出 `formatDateTime, formatPercent, formatScore, reportStatus`。导出 `export_report`，成功后展示 task_id/file_path、可看任务中心、combined 可打开所在文件夹。 |
| `overview.js` | 报表总览：并行读 `reporting.enrollment_report, course_saturation, teacher_workload, room_utilization`；四个概览卡/维度；图表（bar/table）；快捷入口。 |
| `enrollment.js` | 选课报表：`enrollment_report`；按教学班：容量、已选/退课人数、饱和度；KPI 按当前页；柱状图/表格；行详情。 |
| `saturation.js` | 课程饱和度：`course_saturation`；已满/接近满员统计；bar/table；详情。 |
| `teaching.js` | 教师授课报表：`teacher_teaching_report`；教师-课程-角色-工作量-班级规模-排课；按学院/教师筛选。 |
| `workload.js` | 教师工作量：`teacher_workload`；按教师汇总教学班数、工作量、选课人数。 |
| `rooms.js` | 教室占用：`room_utilization`；按教学楼筛选；容量/教室类型/教学班数/已排节次/可用节次/利用率。 |
| `top-courses.js` | Top N 课程：`top_courses`；limit（5/10/15/20/30）、学院过滤；不分页；柱状图/表格。 |
| `export-tasks.js` | 导出任务：`system.list_export_tasks`；按状态筛选/分页（每页 12）；列出任务 ID/类型/状态/请求账号/创建与完成时间/文件或错误；点击行打开任务详情抽屉（含文件路径/错误），可打开任务中心或刷新。页面的 `list` 调用是 `api.call`，没有走 `api.read` 缓存。 |

### 5.8 系统运维（`pages/system/`，8）

| 文件 | 路由 | 主要行为 |
| --- | --- | --- |
| `status.js` | `system.status` | `system.health` + `system.recovery_state`；系统/数据库/结构/协议版本卡、能力摘要、状态详情；刷新；打开任务中心。 |
| `configs.js` | `system.configs` | `system.list_configs`；新建/编辑配置（`system.set_config`）value_type 校验（说明由用户输入 value_type）；系统配置表；刷新。 |
| `ai-service.js` | `system.ai-service` | 管理员维护 AI 服务配置：`system.get_ai_config` 显示当前启用状态/地址/模型/密钥是否已配置/超时/Token/温度/来源；“编辑配置”弹窗调用 `system.set_ai_config`，保存后立即生效；`system.test_ai_config` 测试连接并显示模型回复与审计编号。 |
| `thresholds.js` | `system.thresholds` | `system.list_thresholds`；编辑数值（`system.set_threshold`）；规则 label（平均分/不及格门数/奖学金等）；刷新。 |
| `backups.js` | `system.backups` | `system.list_backups, verify_backup, trigger_backup, restore_backup`；维护面板通过 `get_desktop_state/stop_database/start_database`；停止/启动确认、状态同步；备份详情/校验/恢复抽屉；恢复后需要重新启动数据库；合并/独立前端差异。 |
| `cleanup.js` | `system.cleanup` | 白名单清理（export_task/registration_request/role_request/idempotency_record 等，最终以后端为准）；先 dry-run、正式执行二次确认；`system.run_cleanup`、`system.list_cleanup_batches`；结果批次抽屉；最近批次。 |
| `cleanup-batches.js` | `system.cleanup-batches` | 清理批次只读列表/分页：`system.list_cleanup_batches`；状态、目标表、扫描/删除数、操作人/时间/原因。 |
| `full-states.js` | `full-service`, `full-forbidden`, `full-not-found` | 三个全屏态：`renderServiceUnavailable`（health/maintenance、重新检测、独立前端设置后端地址弹窗 `bridge.set_api_url` 并 reload、备份管理入口）；`renderForbidden`、`renderNotFound`（回工作台/登录/重试等，详见文件）。 |

<a id="csv-transfer"></a>

### 5.9 管理中心 CSV 导入导出页面 `admin/csv-transfer.js`

已有单独章节：[架构文档 §14](frontend-architecture.md#csv-frontend)。这里只列交接时要记住的接口：

- 读取：`admin.list_csv_datasets`、`admin.export_csv`（完整导出 JSON）；raw `GET /api/csv/export/{dataset}?template=1`；raw `POST /api/csv/import/{dataset}?mode=...`（文件）。
- 写入：`app.api.csvUpload`（raw 单文件导入）、`admin.import_csv`（粘贴导入）、`app.api.csvUploadArchive`（raw ZIP 批量导入）；ZIP 的逐文件结果和忽略文件展示在独立结果卡，不与 `drafts` 混用。
- 状态只在页面闭包内（单数据集 `drafts Map`、`archiveState`）；重新进入丢失；没有跨页面上传队列/断点续传。批量 ZIP 是一次性整包提交，不能包含同数据集两个 CSV，且不是全局事务。
- 页面入口：管理中心 → 数据交换 → CSV 导入导出（route `admin.csv-transfer`，permission `admin.all`）。
- 导出列使用 `dataset.export_columns`；可导入列 `dataset.import_columns`；必填 `dataset.required_columns`（展示在 UI 中，实际校验仍由后端）。表中显示的 15 种是后端全部；其他 CSV 工具（报表、辅导员奖学金候选）是导出，不是本模块。
- 用户填写说明不嵌入页面，位于 [CSV 模板填写指南](../../csv-template-guide.md)；每次模板仅表头，必须靠文档/对账理解。

### 5.10 其他页面

| 文件 | 路由 | 主要行为 |
| --- | --- | --- |
| `pages/common/ai-summary.js` | 共用工具（无路由） | `openAiSummaryDialog({app,audience,payload,title,subtitle})`：focus 可选 ≤500 → 角色门面 `ai_summary`；`showAiSummaryResult` 用只读 `openDrawer` 展示纯文本 summary、模型/时间/审计。学生工作台、教师教学班详情、辅导员班级详情三个入口；不在 admin 菜单出现。详见架构 §16.1。 |
| `pages/common/classroom-reservations.js` | `classroom-reservations`（3 条角色路由共用） | 学生/教师/辅导员的教室预约申请与“我的预约”：日期/节次/预计用座查询 `available_classrooms`；`available` 行可申请（purpose、whole_room、requested_seats、每次弹窗生成幂等 key）；我的预约分页/状态筛选/取消；无当前学期显示 callout。门面来自 `ctx.route.facade`；详见架构 §16.2。 |
| `pages/common/profile.js` | `profile` `/profile` | 个人资料与账号/角色摘要；学生可看 `student.profile` 学籍；修改密码 `auth.change_password`（需要旧密码+新密码+确认；成功后 `app.forceLocalLogin` 重新登录）；提交角色申请 `auth.submit_role_request`（可选角色 student/teacher/counselor；说明申请不等于授予）；登录令牌只存内存/sessionStorage 说明。 |
| `pages/common/tasks.js` | `tasks` `/tasks` | `loadTaskCenterData` + `renderTaskSections`；每 20s auto refresh；清理 timer；`system.*` 查看权限按 section。 |
| `pages/common/timetable-view.js` | 工具 | `renderTimetableView({entries,initialView,onViewChange,onEntryClick,emptyTitle,emptyDescription})`；周视图（7 天 × 至少 12 节，按 segment 占格）+ 列表（DataTable）；`scheduleColor(offeringId)` 稳定色。 |

<a id="python-modules"></a>

## 6. 桌面与前端配合的 Python 模块

这些模块不是前端 JS，但没有它们桌面前端无法运行：

| 文件 | 与前端关系 |
| --- | --- |
| `desktop/main.py` | 一体化启动：`runtime_config(store,runtime)` 注入 `apiBaseUrl=gateway_url, mode="combined", desktop=True, bootstrapRequired, preferences, version`；启 `LocalStaticServer(resource_path("frontend"))`。 |
| `desktop/backend_runtime.py` | 启动内嵌 WKGDB + HTTP 网关；手工构造 `AppConfig` 后从 `AppConfig.from_env()` 透传 `ACADEMIC_AI_*`（enabled/base_url/api_key/model/timeout/max_tokens/temperature），并与 `dataclasses.replace` 合并。若不透传，独立后端/一体化桌面里 AI 总结永远返回“未启用”。v1.1.0 修复。 |
| `desktop/frontend_main.py` | 独立前端：`FrontendBridge`、`runtime_config(store)`（`mode="frontend"`）；`--api-url` 写入 store；静态服务器 + 窗口。 |
| `desktop/static_server.py` | 提供 `/`、静态文件、`/js/config.js` 注入、`/__desktop_ping`；安全路径校验。 |
| `desktop/bridge.py` | `BaseDesktopBridge`/`DesktopBridge`/`FrontendBridge` 的 js_api 方法（§10.1 表）。 |
| `desktop/shell.py` | `run_window` 创建 pywebview 窗口，geometry 持久化，启动 runtime 预检（`select_desktop_runtime`）→ 务必保持。 |
| `desktop/config.py` | `ConfigStore`（默认值、读写 config.json、`set_preferences`/`set_window`/`update`）、`combined_defaults`/`frontend_defaults`、`resolve_app_data_dir`、`resource_path`。 |
| `scripts/build_desktop.py` | 把 `frontend/` 作为 PyInstaller datas 打进 `_internal/frontend`（unified 与 frontend-only）；HTML/JS/CSS 的源目录仍然是 `frontend/`。 |

## 7. 资源与生成物

- `frontend/assets/vendor/echarts/echarts.min.js`：本地 ECharts（未压缩用于调试？实际是 min）；不要改成 CDN。`ensureEcharts` 只加载一次。
- `frontend/css` 6 个文件见架构 §12。
- 没有图片/字体二进制依赖；图标是 `components/icon.js` 中的内联 SVG path，品牌图形也是 SVG。
- `build/`、`*.spec` 等是生成物/被忽略，不手动编辑；源码运行改 `frontend/` 即可，桌面发布需重新构建。
