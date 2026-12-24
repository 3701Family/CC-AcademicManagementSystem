# 前端维护与验收指南

本文是动手改前端时的操作手册：先看 [前端架构与运行原理](frontend-architecture.md) 和 [前端模块清单](frontend-modules.md)。以下命令默认在仓库根目录执行（PowerShell）。

## 1. 本地运行方式

### 浏览器模式（改 CSS/JS 最快）

```powershell
# 终端 A：启动一个可用的后端网关；若没有已有环境，先看根 README 的“本地源码运行”段
# 终端 B：只托管静态前端（不做 build）
python -m http.server 19090 --bind 127.0.0.1 --directory frontend
```

打开 `http://127.0.0.1:19090/`。`frontend/js/config.js` 默认连接 `http://127.0.0.1:8080`。它是浏览器开发默认值，**修改它之前先确认没有把本机地址误提交成部署配置**。

浏览器模式限制：`#/setup` 需要 pywebview 桥（会提示“当前不是桌面初始化环境”）；备份管理不能停/启内嵌 WKGDB；独立前端的“设置后端地址”不出现；Native 保存走 Blob 下载。

### 源码启动桌面端

```powershell
python -m desktop.main                              # 一体化：后端 + 网关 + WKGDB + pywebview + 静态前端
python -m desktop.backend_main --port 8080          # 独立后端（含 WKGDB / HTTP）
python -m desktop.frontend_main --api-url http://127.0.0.1:8080   # 独立前端壳
```

依赖与版本见根 `requirements.txt` 和根 README。主题/密度/窗口几何在后端传入的 `ConfigStore` 与 WebView storage 持久化；改了 Python 侧配置注入，要重启进程，不是刷新页面就能生效。

### 启用 AI 总结（管理员页面配置优先）

AI 默认关闭，调用 `student/teacher/counselor.ai_summary` 会返回 503“AI 总结功能未启用”，前端表单会保留并显示该错误。管理员在“系统运维 → AI 服务配置”（`system.ai-service`）页面填写 Base URL、模型、API Key 并勾选启用后保存，立即生效、无需重启；同一页可测试连接。该页面通过 `system.get_ai_config` / `set_ai_config` / `test_ai_config` 维护数据库 `ai_service_config`；密钥不回显、留空保持、可勾选清除。

没有页面配置记录时的环境变量回退仍保留，便于自动化/首次预填。在**启动后端进程之前**给进程环境设置以下变量，再启动 `python -m desktop.main` 或 `python -m desktop.backend_main`（参数与模型说明见 [special-features.md](../../special-features.md)）：

```powershell
$env:ACADEMIC_AI_ENABLED = "true"
$env:ACADEMIC_AI_BASE_URL = "https://your-openai-compatible-host/v1"
$env:ACADEMIC_AI_API_KEY = "不要提交到仓库"
$env:ACADEMIC_AI_MODEL = "your-model"
python -m desktop.main
```

v1.1.0 的 `desktop/backend_runtime.py` 已把 `ACADEMIC_AI_*` 透传进 `AppConfig`（之前一体化和独立后端的手工 AppConfig 漏了这些字段，导致设置了环境变量仍显示未启用）。这些环境变量只在数据库还没有 AI 配置时生效；改它们要重启进程。一旦管理员在页面保存过配置，以数据库记录为准，保存即立即生效。不要在页面代码里存/打印 API key。没有真实模型时，可用本地 OpenAI 兼容 mock 服务联调成功/失败/空返回路径。

### 打包

```powershell
python -m scripts.build_desktop
```

产物 `build/AcademicManagementSystem`、`build/AcademicFrontend`、`build/AcademicBackend`（onedir）。前端资源随 PyInstaller `datas` 复制到 `_internal/frontend`；只改 `frontend/` 不会更新已有 exe。发布包必须整文件夹分发（exe + `_internal`）。

**本机验收提醒**：在 DSH 的 Low integrity 工作区（例如 `D:\database\...`）里直接运行 `.exe`，会在前端 JS 开始前就因 pythonnet 无法加载而失败。请把发布 zip 解压到工作区外的普通目录（如 `D:\AcademicManagementSystem-v1.1.1`）再运行；源码开发时浏览器模式不受这个问题影响。详见 §7。

## 2. 加一条页面 / 路由的标准流程

以新增一个只读页面 `admin.example` 为例（实际权限码必须由后端 RBAC 支持）：

1. 新建页面模块 `frontend/js/pages/admin/example.js`：

```js
import { html, renderHtml } from "../../core/dom.js";

export async function render(ctx) {
  const { app } = ctx;
  const data = await app.api.read("admin", "list_examples", {}); // 后端方法须存在
  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`<h1 class="page-title">示例页</h1><p>${data?.message ?? "—"}</p>`);
  return root;
}
```

页面返回值必须是 DOM Node（或 HTML 元素）；不能只 return HTML 字符串让 `renderPage` 处理（`container.replaceChildren(result instanceof Node ? result : el(result))` 虽会 `el(result)`，但统一返回 Node 最稳）。如果页面需要清理定时器/图表，`ctx.onCleanup(() => ...)`。

2. 在 `frontend/js/routes.js` 的 `routes` 添加：

```js
{
  name: "admin.example",
  path: "/admin/example",
  title: "示例页",
  layout: "shell",
  component: "admin-example",
  public: false, requiresAuth: true,
  permissions: ["some.permission.code"], // 以实际后端权限为准；admin 角色在 UI 会自动通过
  readOnly: true, needsSemester: false,
  facade: "admin",
},
```

3. 在 `frontend/js/page-loader.js` 的 `loaders` 加：

```js
"admin-example": () => import("./pages/admin/example.js"),
```

如果需要特殊导出名（例如 `renderAdmin`），同时加到 `exportByComponent`。

4. 如需要侧栏入口，在 `frontend/js/menu.js` 对应 section/group 的 `items` 加 `{ label: "示例页", route: "admin.example", icon: "file" }`。`section()` 会按 `session.canAccess(route)` 过滤；不存在的 route 会被过滤掉。图标名必须在 `components/icon.js` 中已有（否则回退 info 图标）。

5. 后端权限码必须真实存在并在角色 seed/权限表里配置；否则只有 `admin` 角色能通过前端守卫，其它角色看不到菜单或 403。路由守卫不是授权：后端接口必须做权限检查。

6. 更新 [路由权限总表](frontend-route-map.md) 与 [模块清单](frontend-modules.md)，再跑下面的验收检查单。

### 页面内常用入口

- 跳转：`ctx.navigate("route.name", {id: 1}, {tab: "stats"})`；替换当前：`ctx.replace(...)`；重置栈：`ctx.reset(...)`。
- 更新当前查询串：`ctx.setQuery({ ... })`；更新后需要自己重新读取数据（不会自动 rerender）。
- 状态：`ctx.node.state`（同一次页面实例保留），query 里的筛选参数（分享/刷新保留）。页面关闭清空 `node.state` 只在切学期/显式 reset 时；`ctx.refresh()` 保留。
- 提示：`import { toast } from "../../components/toast.js"; toast.success("标题","说明"); toast.error(error); toast.operation(result,"成功说明")`。
- 错误面板/内嵌错误：`renderErrorPanel(error,{onRetry})`；`app.handleActionError(error)` 可处理通用 toast（不会处理 auth）。
- 防并发：用自己的局部锁（如 `busy`/`submitting`/`loading`） + `try/finally` 复位；别假设 `api.read` 是同步。

<a id="admin-list"></a>

## 3. 添加一个标准管理列表页

大多数管理中心页面只需写配置并调用 `renderAdminList`。最小示例（字段/方法只是示例）：

```js
import { html } from "../../core/dom.js";
import { statusBadge } from "../../components/status-badge.js";
import { fetchAdminOptions, renderAdminList, selectField, textField } from "./admin-kit.js";

export async function render(ctx) {
  const { options: majorOptions } = await fetchAdminOptions(ctx, "majors");
  return renderAdminList(ctx, {
    eyebrow: "Organization",
    title: "示例管理",
    description: "说明这个列表维护什么。",
    listMethod: "list_examples",        // 后端返回 PageResult<{items,total,page,page_size}>
    idKey: "example_id",
    filters: [
      { name: "keyword", label: "关键词", type: "search", placeholder: "名称 / 编码" },
      { name: "major_id", label: "所属专业", type: "select", valueType: "number", options: majorOptions, placeholder: "全部", searchable: true },
    ],
    columns: [
      { label: "名称", render: (row) => html`<span class="cell-main">${row.name}</span><span class="cell-sub mono">${row.code}</span>` },
      { label: "状态", render: (row) => statusBadge(row.status) },
    ],
    rowKey: "example_id",
    rowClick: (row, context) => context.navigate("admin.example-detail", { exampleId: row.example_id }),
    rowActions: [
      { key: "detail", label: "详情", icon: "eye", handler: (row, { ctx: c }) => c.navigate("admin.example-detail", { exampleId: row.example_id }) },
    ],
    create: {
      label: "新建示例",
      title: "新建示例",
      fields: [
        textField("编码", "code"),
        selectField("所属专业", "major_id", majorOptions, { valueType: "number", placeholder: "请选择专业", searchable: true }),
      ],
      method: "create_example",
      successText: "创建成功",
      // buildPayload: (values) => ({...values, extra: ...}), // 需要改写 payload 时
    },
    emptyTitle: "暂无示例",
    emptyDescription: "先维护前置数据，再新建示例。",
  });
}
```

`renderAdminList` 约定/易错点：

- `filters` 的 `name` 直接作为 list payload 字段（`keyword` 也在此列）；`filterPayload` 只在 `field.type === "number"` 或 `field.valueType === "number"` 时转数字。后端 DTO 使用 `major_id` 这类数字字段时记得给 filter 加 `valueType:"number"`。
- `query.page` 是 URL 里的字符串；列表组装 payload 时 `Number(query.page)`；分页改变会用 `ctx.setQuery` 写回并重新 `load`。
- `columns`、`headerActions`、`create.fields`、filter.options 都可能是 `async (ctx)=>...` 函数（`renderAdminList` 会 await）；不要在对象字面量里漏写 `async`。
- 列表页第一次 loading 显示 `tableSkeleton`；后续刷新保留现有内容避免闪烁；新数据 `data` 存在闭包，不在 `ctx`/DOM。刷新用返回的 `load(force)` 或 `ctx.refresh()`（会重新执行整个 `render`，选项也会重取）。
- `rowActions` 的 `visible(row,ctx)` 为真才显示；`handler(row,{ctx,reload,getData,button})` 可自己弹窗/导航。点击行时交互元素（按钮/链接/input/select/textarea/label/[data-row-action]）不会触发行回调。
- 新增表单 `create.method` 完成后 `toast.operation` + `ctx.refresh()`；出错表单保持打开。`create.buildPayload(values,ctx)` 用于 number 转换、补默认字段或重命名；不要依赖 `openFormDialog` 自动把空值变 null，除非字段设 `nullOnEmpty`。
- 无 `create` 就是只读列表；`headerActions` 可给“刷新”“导出”等额外按钮。选项来源全部在 `OPTION_SOURCES`（见模块清单）；缺来源要扩展它，`fetchAdminOptions` 会抛“未知管理员选项来源”。
- `fetchAllAdmin` 默认最多 10 页×200 条；大表不要用它做全量分析，只用于下拉选项。

## 4. 添加一个报表页

1. 新建 `pages/reporting/<name>.js`，写 `config(facade)` 并同时导出 `render` / `renderAdmin`（如果需要管理端别名），可照抄 [top-courses.js](../../../frontend/js/pages/reporting/top-courses.js)。
2. `renderReportPage` 的 config 关键键：

| 键 | 用途 |
| --- | --- |
| `facade`、`method` | 列表请求；要确保后端两个 facade（reporting/admin）都有该方法，或只为实际使用的 facade 建路由 |
| `exportMethod`、`reportType` | 导出调用（现多为 `export_report`，`reportType` 如 `enrollment`、`course_saturation`、`teacher_workload`、`room_utilization`、`top_courses` 等） |
| `buildFilters(reportCtx)` | 返回字段数组，必须包含 `semesterFilter(reportCtx)`（可加 `collegeFilter`/`teacherFilter`/自定义）；返回空数组会省略 |
| `defaults`、`paginated`（默认 true）、`pageSize` | 默认查询与是否分页；Top N 用 `paginated:false` |
| `columns` / `rowDetail(row,reportCtx)` | 表格列与详情抽屉；`rowDetail` 存在时表格自动追加“详情”按钮并支持行点击（但图表点击通过 `onItemClick`） |
| `summary(rows,data,reportCtx)` | KPI 卡数组（`kpiCard(...)`）；默认基于**当前页 rows**（除 `data.total` 等） |
| `chart(rows,data,reportCtx)` | 返回 `{title,subtitle,modes,labels,height,buildOption,clickRows,...}`；`modes` 目前仅 `bar/pie/table`；`clickRows` 只有该表无法一一对应 rows 时才需要 |
| `exportPayload(query,reportCtx)` | 导出请求的 DTO；务必 `Number(...)` 处理数字 id/limit |
| `canExport(reportCtx)` | 当前实现通常 `rc.canExport`，其值来自 `session.hasPermission("reporting.export")` |
| `onLoaded(data,reportCtx)` | 可选，加载完成回调 |

`getReportContext`：当前学期来自 session（否则 `admin.get_current_semester` 并 set）；下拉学期/学院/教师只在 session 有对应管理权限时加载（`teaching.semester.manage`、`org.college.manage`、`org.teacher.manage`）。不要假定所有角色都有这些下拉数据；没有选项时 `collegeFilter`/`teacherFilter` 返回 null（filter 被过滤）。

报表按钮“导出当前报表”：`confirmAction` → `app.api.call(config.facade,config.exportMethod,payload)` → 显示成功卡（task_id、row_count、file_path）。非 `frontend` 且桥有 `reveal_file` 才有“打开所在文件夹”；独立前端文件在后端机。导出完成后 `events.emit(TASK_UPDATED)` 供任务中心刷新。

## 5. 调 API 的常用规则

- **读**用 `app.api.read(facade,method,payload,{force})`（15s 内存 cache）；需要最新数据（刷新/变更后）用 `{force:true}`，或改 `app.api.call(...)`。写后读不要等缓存自然过期：写成功 `ApiClient` 已 `cache.clear()`，但页面本地 `data` 变量还需重新 `load()`/`ctx.refresh()`。
- **写**用 `app.api.call(facade,method,payload,options)`。可幂等的方法必须按 §6.3 的 scope/key 模式；不要每次重试生成新 key。
- 新查询方法如果名字不在 `#isReadOperation` 前缀里，也会被当写操作（会清缓存，结果仍正确）；如果希望缓存，把方法命名成 `list_*`/`get_*` 等，或显式补正则。
- 列表页首屏必须处理无数据、无当前学期、部分失败（`Promise.allSettled` 模式可在 dashboard 文件参考），不要直接让 `Promise.all` 的一个 403 把整页打空（除非页面本就依赖该数据）。
- 数字 ID 一律 `Number(...)` 后放进 DTO（或确保 payload builder 做了 `valueType` 转换），不要把 query string 原样传入期望 int 的 DTO。
- 修改成功/失败统一用 `toast.operation` 或 `toast.error(error)`；页面级读取失败用 `renderErrorPanel(error,{onRetry})`。错误映射里 `kind:"permission"` 会由 app 路由到 forbidden（页面内调用则 toast），不要重复弹两次。

## 6. 改 UI/交互的规则与坑

### 6.1 HTML 转义

只通过 `html` 模板插入后端数据，不要手动拼字符串再 `innerHTML`。需要渲染嵌套 `html` 用 `${...}`；只有完全可信的应用自造片段才 `raw()`。`renderDataTable` 的 `column.render` 返回 `html`/字符串都可以，但后端字段必须经表达式自动转义。

**坑（v1.1.0 修复）**：不要写 `renderHtml(\`... ${icon(...)} ...\`)`（普通模板字符串）。`renderHtml` 会把普通字符串整体转义；`icon()` 的 `SafeHtml` 在普通模板里先变成 SVG 文本，转义后就会显示源代码。`chart-card.js` 的 `renderEmpty()` 曾因此让“暂无可视化成绩”等图表空态显示 `<svg ...>` 源码，已改成 `renderHtml(html\`...\`)`。所有模板插值都用 `html` 标签。

### 6.2 弹层、表单与维护模式

- 用 `openFormDialog` / `confirmAction` / `openDrawer` 而不是自己造 modal；它们提供焦点陷阱、Escape、遮罩与可访问性。
- 写入表单提交按钮默认 `data-write`；如果这个操作在“维护模式”下仍必须可用（如备份管理里的恢复/创建备份、辅导员分配？现有代码的 `allowInMaintenance:true` 点见下），显式传 `allowInMaintenance:true` 并确认后端确实允许。`data-write-allow` 在 `app.js` 里预留可豁免某个祖先节点，但当前代码没有使用。
- 现有 `allowInMaintenance: true` 出现在 `admin/counselors.js`（分配班级）、`admin/schedules.js`（教室课表查询弹窗）、`system/backups.js`、`system/full-states.js`（设置后端地址）。如果改动这些业务，请确认是否仍符合维护模式的产品意图。
- 不是所有 `<button>` 都是写入；但发起 POST 的按钮需要 `data-write`。仅给 `<button>` 加 `disabled` 不等于全局维护拦截；维护模式靠 click capture + `[data-write]`。

### 6.3 清理、竞态与刷新

- 异步渲染前取 `const token = ++pageToken` 是 app 的事；页面自己 tab 切换也用局部 `tabToken`（`teacher/offering.js`、`counselor/class.js`）丢弃迟到响应。新增多 tab/搜索时必须复制这个模式，否则旧请求会覆盖新 tab。
- `setInterval`、`ResizeObserver`、自定义 `document`/`window` listener、ECharts 实例必须在 `ctx.onCleanup` 清理；否则导航后还在跑、会报错或浪费。
- `ctx.refresh()` 会重新调用 `render(ctx)`，不是只重新加载当前 tab 的数据；有内部 tab 状态请放在 `ctx.node.state` 或 `ctx.query.tab`，否则刷新会重置。`teacher/offering.js` 同时用了 query.tab 与 node.state。
- `app.currentTitle` / `document.title` 由 app 根据 route.title 设置；页面不要自行覆盖（除非有明确需求）。

### 6.4 图表

- 用 `createChartCard`；必须 `destroy()`（`ctx.onCleanup` + 重绘前）。`chart-card` 的 `buildOption(mode)` 在 `mode` 为 `bar` 或 `pie` 时调用；不要返回 `line`/`heatmap` 并假设 `modes` 支持——当前 `chart-card` 的 modeMeta 只注册了 bar/pie/table。
- `buildLineOption`/`buildHeatmapOption` 是未接 UI 的工厂，可在新增 mode 时再用（要同时改 chart-card 的 `modeMeta` 和 render 逻辑，并验证主题/销毁）。
- 图表的数据与表格数据来自同一数组；如果图表只展示 Top 8，点击定位需用 `clickRows`/对应映射，否则 `onItemClick` 的 `params.dataIndex` 会错位。
- 修改主题色请改 CSS 变量（`tokens.css`/`themes.css`），图表配色自动更新；不要在 option 里硬编码浅色。
- 空态也会插入 `icon()`；`empty` / `emptyTitle` / `emptyDescription` 仍走同一个 `renderEmpty` 模板。v1.1.0 修掉了空态图标被转义的问题，改这块时务必用无数据的真实页面（例如没有已发布成绩的学生工作台）验证 `.state-icon svg` 正常渲染且文本不含 `<svg`。

<a id="searchable-select"></a>

### 6.5 搜索式实体选择（v1.1.1，必须遵守）

**凡是从已有数据中选院系、专业、班级（行政班）、课程、教学班、教师/人员、教室、学期、权限等可能有很多条的实体引用，一律用搜索式下拉。** 不要用原生 `<select>`、普通文本框让管理员手填名称/ID，也不要把大量实体摊成平铺 `checkboxes`。少量固定枚举（状态、性别、星期、评分、教学班类型、清理目标等）仍用原生 select。

表单/筛选栏的写法：

```js
// 单选：selectField 的普通参数 + searchable:true
selectField("所属学院", "college_id", collegeOptions, { valueType: "number", searchable: true, placeholder: "请选择学院" })

// 已手写的字段对象
{ name: "major_id", label: "所属专业", type: "select", valueType: "number", options: majorOptions, searchable: true }

// 多选（仍是 checkboxes 的字符串数组语义）
{ name: "offering_ids", label: "教学班（可多选）", type: "checkboxes", options: offeringOptions, searchable: true, required: true }
```

- `form-panel.js` 已自动为 `searchable:true` 的 select/checkboxes 渲染搜索式控件并调用 `enhanceSearchableSelects`；`filter-bar.js` 对带 searchable 的 select 同样处理。字段名、`valueType:"number"`、`required`、`validate`、`options` 的形状都不变。
- `createFilterBar` 重置会清空搜索式控件；如果页面自己的 `onReset` 需要恢复默认（如报表当前学期），必须像 `report-kit.js` 那样再调用 `setSearchableSelectValues(form, query)`。不要只改原生 `select.value`。
- 非弹窗/非筛选栏的工具栏（如 `schedules.js`、`offering-teachers.js` 的“选择教学班”）用 `searchableSelectHtml({ id, name:"offering_id", options, value, allowEmptyOption:false, extraClass:"search-select-inline" })` → 插完 HTML 后 `enhanceSearchableSelects(root)` → 监听 wrapper 的 `search-select-change`，用 `getSearchableSelectValue(wrapper)` 读取；不要再 `.value` 或监听原生 `change`。
- 组件细节：隐藏 input（多选多个同名）保证 FormData 可用；搜索匹配 label + `keywords`，一次最多渲染 80 个匹配，超过提示继续输入；菜单挂 `document.body` 固定定位以躲开 modal 的 overflow；Escape 由 overlay 优先交给下拉菜单，不会一下关掉整个弹窗；`Tab`、↑↓、Enter 均可用。完整 API 见 [架构 §17.2](frontend-architecture.md#searchable-select-architecture)。
- `fetchAdminOptions` 的 options 自动带 `keywords`（名称、编码等），无需为搜索另外准备映射。仍由 `fetchAllAdmin` 客户端读取（默认最多 10×200 条），不是后端远程分页搜索；数据规模超过该上限前要改成服务端搜索。
- **教师所属学院是外键**：`teachers.js` 列表读 `college_name`（回退 `department` 仅兼容旧数据），新建表单提交 `college_id`、不再有 `department` 文本框，筛选也可用 `college_id`。不要在新代码里写 `department` 自由文本；CSV 的新列是 `college_code`。
- 可用教室/整间预约：新后端的整间活动要求该时段没有任何 `pending/approved` 预约和教学排课（比“余座足够”更严格）；页面文案与提交错误要如实显示，不要在前端自行放宽或承诺整间一定可约。

## 7. 桌面桥与构建注意

### 7.1 新增桥方法

1. `desktop/bridge.py`（Base / Desktop / Frontend 选对类）加同步或异步方法；JS 侧 `await window.pywebview?.api?.method?.(...)`，返回值约定 `{ok:true,...}` / `{ok:false,message}`。
2. 权限/能力判断：页面必须检查具体方法是否存在和 `app.config.mode`，参考 `backups.js` 的 `desktopAvailable`；不要只看 `window.pywebview`。
3. 在浏览器模式要优雅退化（提示或隐藏按钮），不要抛异常；桌面桥调用失败与业务错误分开处理。
4. 修改 Python 侧后要重新打包/重启；`frontend_main.py` 与 `main.py` 的 `runtime_config` 要同步需要的新配置键。
5. 记得更新 [模块清单 §6](frontend-modules.md#python-modules) 与 [架构 §10](frontend-architecture.md#desktop-bridge)。

### 7.2 桌面打包与资源

- `desktop/main.py` 与 `frontend_main.py` 都通过 `resource_path("frontend")` 找资源；PyInstaller onedir 下为 `_internal/frontend`。改路径/新增静态资源要确保 `scripts/build_desktop.py` 的 datas 包含整个 `frontend/`（现在是整目录复制，通常无需改）。
- `static_server.py` 的 MIME 映射对 `.js/.css/.svg/.png/...` 已包含；新增不常见后缀（wasm、map 等）要补 MIME，否则可能被当成 octet-stream。
- ECharts 通过 `import.meta.url` 得到本地 URL；移动 vendor 文件要同步 `chart-adapter.js` 的 `ECHARTS_URL` 相对路径。

<a id="testing"></a>

## 8. 测试与验收现状

### 8.1 仓库里可重复运行的测试

```powershell
$env:PYTHONPATH = (Get-Location).Path
python -m unittest discover -s academic_backend/tests -p "test_*.py" -v
python -m unittest discover -s academic_http/tests -p "test_*.py" -v
```

这些是 Python 后端/HTTP 测试，**不覆盖前端 JS**（`academic_backend/tests/integration/test_csv_transfer.py` 校验 15 个数据集的 CSV 行为，但不渲染前端页面）。

### 8.2 历史前端/GUI 验证（未纳入仓库）

开发机工作目录 `D:\database\.tmp-ui\` 曾有外部 Playwright/Python 脚本（忽略目录，不属于仓库，可能已被清理；接手后不能假设存在）：

| 脚本 | 覆盖点 |
| --- | --- |
| `test_unified_gui.py` | 一体化 exe：首次初始化→登录→偏好→CSV 页面(15 数据集、raw 导出、模板、粘贴/文件导入、错误行)→系统备份(停止/冷备/校验/恢复/启动)→关窗；`TEST_FALLBACK=1` 走 fallback app data。**注意：它设置了 `ACADEMIC_APP_DATA_DIR` 与 `ACADEMIC_PYTHONNET_RUNTIME_DIR`/`ACADEMIC_WEBVIEW_RUNTIME_DIR` 覆盖并预置 runtime；因此不能作为“默认路径能启动”的证据。** |
| `test_frontend_gui.py` | 独立前端 exe（连接开发网关）；登录、CSV 页面等。需要外部后端/网关先启动。 |
| `test_backend_exe.py` | 独立后端 exe 的 health、路由、CSV；不是前端 UI 测试。 |
| `check_csv_ui.py` | 浏览器模式 Playwright：CSV 页面；需要开发网关 + 静态服务器。 |
| `check_special_features_ui.py` | v1.1.0 浏览器模式 Playwright（外部开发脚本）：用 fresh 临时 DB + 本地 mock OpenAI 兼容服务，走管理员行政班课程分配、ZIP 批量导入、学生无成绩图表空态、三角色 AI 总结、学生预约→管理员批准→学生取消。需要本地源码后端、静态服务器；不是仓库内测试套件。 |
| `check_searchable_selects_ui.py` | v1.1.1 外部 Playwright 走查：教师列表显示学院名、学院筛选搜索/选择/重置、新建教师通过搜索式人员/学院下拉提交 `college_id` 并回读 `college_name`、Escape 只关下拉不关弹窗、排课工具栏教学班搜索切换、报表筛选重置保留默认学期。 |
| `test_doc_examples.py` | 从 `docs/csv-template-guide.md` 抽 15 个示例逐数据集调用真实后端；验证 15/15、20 行全部 created、error_rows=0，offerings 完整导出回导 skipped=1/errors=0。 |
| `test_selector_gui.py` / `test_unlabeled_default_launch.py` | pythonnet runtime 选择/外部目录默认启动探索脚本，非正式测试套件。 |
| `check_reporting.py`、`check_counselor.py`、`check_system.py`（历史） | 早期浏览器走查脚本；以当前代码为准，不保证仍可直接运行。 |

这些脚本依赖外部 `D:\python` / `D:\database\.tooling`（Playwright）与开发网关，**不是 `npm test` 或 CI**。若要继续维护，建议把关键烟测整理进仓库（选型与入 CI 仍是待办）。

<a id="low-integrity"></a>

### 8.3 最近一次真实验收

- **v1.0.2 官方整合包**从 `build/...` 的 zip 解压到工作区外 `D:\AcademicManagementSystem-v1.0.2\AcademicManagementSystem`，**不设置任何 `ACADEMIC_*` / `PYTHONNET_*` 环境变量**（仅设 `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS` debug 端口用于自动化，不影响启动逻辑），结果：`application data directory: C:\Users\cljsama\AppData\Local\AcademicManagementSystem`；`desktop.clr using bundled pythonnet runtime at D:\AcademicManagementSystem-v1.0.2\...\_internal\pythonnet\runtime`；真实窗口「学业管理系统」；CDP 读取到 `#/setup` 的 `#setup-title` 文案「初始化系统管理员」；关闭退出码 0。
- 同包放在 `D:\database\...\build\AcademicManagementSystem`（DSH 工作区）仍然失败：`Failed to resolve Python.Runtime.Loader.Initialize from ...\data\runtime\pythonnet\runtime\Python.Runtime.dll`。根因是 Low integrity label 导致 .NET Zone=Internet（`Zone.CreateFromUrl` 实测），不是前端路由/静态服务器问题。
- v1.0.2 之前用 `ACADEMIC_*` 覆盖变量运行的旧 GUI 测试**不能算作默认启动验收**；这是已经犯过的错，不要再复述为“已验证”。
- **v1.1.0（源码后端 + 浏览器模式）**：fresh 临时 app data 启动 `desktop.backend_main`，本地 mock AI 提供 `/v1/chat/completions`；真实 WKGDB。已走通：学生工作台空态 `.state-icon svg` 数量 1 且空态文本不含 `<svg`；学生/教师/辅导员三种 AI 总结均打开结果抽屉（3 次 mock 请求）；学生查询可用教室→整间活动预约待审核→管理员填备注批准（状态“已通过”）→学生取消（“已取消”）；管理员分配行政班课程新选课 1 人；CSV 页上传含 `colleges.csv` + `notes.txt` 的 ZIP，显示逐文件结果与 ignored 文件，并用 API 核对学院已创建。控制台 pageerror=0（四角色页面）。
- **v1.1.0 打包版**：① 把 `build/` 三个目录复制到普通目录 `D:\AcademicManagementSystem-v1.1.0`；用打包的 `AcademicBackend.exe`（临时 `ACADEMIC_APP_DATA_DIR` + 本地 mock AI 环境）配合打包的 `_internal/frontend` 静态资源在浏览器模式重跑同一套端到端脚本，全部通过、四角色 pageerror=0（这一步用了 ACADEMIC_* 环境，只用于功能验收，不作为默认启动证据）。② 一体化 `AcademicManagementSystem.exe` 从该普通目录**未设置任何 `ACADEMIC_*` / `PYTHONNET_*` 覆盖**启动（仅临时设 `LOCALAPPDATA` 到隔离目录 `D:\AcademicManagementSystem-v1.1.0\clean-localappdata` 与 WebView2 remote-debugging 参数）：日志显示 `desktop.clr using bundled pythonnet runtime at D:\AcademicManagementSystem-v1.1.0\AcademicManagementSystem\_internal\pythonnet\runtime`；真实窗口「学业管理系统」出现；首次进入 `#/setup` 显示「初始化系统管理员」；CDP 读到 `app.config.version="1.1.0"`、`mode="combined"`，四个新页面 JS 模块均 HTTP 200，打包 routes 包含新路由；正常关窗后进程退出码 0。没有修改实际 `%LOCALAPPDATA%` 里的用户数据。
- **v1.1.1（搜索式实体选择 + 教师学院外键，2026-12-25）**：源码后端 + 浏览器模式：fresh schema 3 数据；行政班课程分配改为在搜索式单选/多选控件中选择教学班（输入 `CS101` 后点击选项，Escape 只关下拉、不关弹窗）；教师管理显示「计算机科学与技术学院」，学院筛选搜索 `ZIPUI`→1 项、选 `计算机`→1 项并应用/重置；通过新建教师弹窗的搜索式人员/学院下拉提交 `college_id=1`，API 回读 `college_name`；排课页工具栏教学班下拉从原生 select 换成搜索式控件，切换到 02 班后 hash 更新为 `offering_id=2`；报表筛选 reset 后当前学期仍为 `1`。另验证过滤键盘 Enter 选择、空搜索式必填字段：wrapper 获得 `is-invalid`、焦点落到 trigger、错误文案「请填写关联人员」。四角色页面 pageerror=0。① 打包后端 + 打包 `_internal/frontend`：同一套特殊功能回归与搜索式选择走查全部通过。② 一体化 `AcademicManagementSystem.exe` 复制到 `D:\AcademicManagementSystem-v1.1.1`，以隔离 `LOCALAPPDATA`、**未设任何 `ACADEMIC_*` / `PYTHONNET_*`** 启动：bundled pythonnet 正常；窗口「学业管理系统」正常；`app.config.version="1.1.1"`；`searchable-select.js` 及新页面模块 HTTP 200；关闭退出码 0。

<a id="acceptance-checklist"></a>

### 8.4 前端改动的验收检查单

**每次改前端至少手工/用自动化验证：**

- [ ] 修改页面能通过浏览器/桌面实际加载（不是只读源码）；控制台无未捕获异常、无 404 静态资源（尤其 ECharts/字体/CSS）。
- [ ] 刷新当前 hash、直接打开详情深链、浏览器后退、侧栏返回，页面标题/高亮正确，数据可恢复。
- [ ] 对应角色能看到入口；无权限角色看不到菜单且直接输入 hash 会落 `forbidden`；退出/过期 token 会回登录。
- [ ] 所有成功路径有 toast/状态更新；错误路径（400/403/404/422/500/超时）有可读提示且不会留下卡死 loading。表单提交按钮在 `finally` 恢复。
- [ ] 维护模式/health 非 ok 时，新写入按钮被拦截或明确禁用；只读查询仍可用（若产品要求）。
- [ ] 刷新/离开页面后无定时器、ChartCard 实例、ResizeObserver、document 监听残留（至少检查代码并在 console 观察）。
- [ ] 空数据、无当前学期、无权限、网络不可用；筛选/分页恢复；分页超出时回到有效页。
- [ ] 改动 `routes.js`/`page-loader.js`/`menu.js` 三者一致；`ctx.setQuery` 的 key 与筛选字段一致。
- [ ] 改 CSV/导出时，桌面保存与浏览器下载都验证；中文逗号/引号/BOM/文件名正确；CSV 错误行号显示。
- [ ] 改 AI 总结时，确认未启用（关闭配置或无配置且环境变量关闭）的 503 在表单里可见；管理员在“AI 服务配置”页保存启用后可立即调用（或 mock 时）summary 以纯文本/pre-wrap 显示，不走 HTML；三种角色入口都可用，管理员只有配置页、没有 AI 总结入口。
- [ ] 改教室预约/行政班分配时，确认只有可用教室有申请按钮、整间/按座的 seat 值合法、弹窗内重试复用同一个幂等 key、审核后 reload、排课自动取消提示读取的是 `data.cancelled_reservations`；分配结果展示 assigned/existing。
- [ ] 改 ZIP 导入时，确认逐文件状态（completed/completed_with_errors/failed）、failed 的 `result:null` 不崩、ignored_files 可见、整包 ValidationError 用 toast 显示、成功/失败都不会让数据库假装回滚。
- [ ] 若改公共样式，至少检查浅/深主题、normal/compact 密度、1080px 以下侧栏、表格窄屏；尊重 `prefers-reduced-motion`。
- [ ] `git diff --check`、静态语法加载（浏览器实际 import 所有改动模块）；更新相应 docs。

<a id="limits"></a>

### 8.5 已知限制与待办

以下是当前真实状态/坑，不是“看起来没 bug”。接手后按优先级处理或至少告知使用者。

1. **ZIP 批量导入已实现（v1.1.0），但仍有边界**：页面顶部 ZIP 卡片把多个 `<dataset>.csv` 一次提交到 `POST /api/csv/import-archive`，固定按依赖顺序 `colleges→majors→classes→persons→accounts→counselors/teachers/students→courses→prerequisites→semesters→classrooms→offerings→offering_teachers→schedules` 处理；逐文件展示 `completed/completed_with_errors/failed`、行错误和 ignored_files。**不是全局事务**，前面成功不会回滚；ZIP 不能含同数据集多个 CSV；整包最多 256 条目、单个 CSV 解压 16MiB、CSV 总解压 64MiB，HTTP 默认请求体上限 1MB（可 `--max-body-bytes` 调大）；没有“下载全部模板 ZIP”按钮，单数据集面板仍保留。不要把图片/隐藏文件/大小写重复文件或任意非规范文件名当成一定可用。
2. **Low integrity 工作区导致桌面 .NET 失败**：见 §8.3/根 README。产品前端无法修复；发布包应解压到普通文件夹。工作区内直接运行仍会失败；v1.0.2 的 `select_desktop_runtime` 在本地工作区也找不到可加载路径（C: 候选受 DSH 权限限制）。不要把它误诊成 `config.js` 或数据目录问题。
3. **没有前端自动化测试 / CI**：见 §8.1-8.2；现有验证脚本在仓库外。修改后别只靠“我读了一遍”；至少实际加载页面。Node/浏览器测试可后续补。
4. **报表导出任务权限不一致**：`reporting.exports`/`admin.reports.exports` 守卫 `reporting.view`，但 `system.list_export_tasks` 后端要求 `system.export.manage`。给 role 只授 `reporting.view` 时页面会报无权限；要么授予两个权限，要么后续调整（未改）。
5. **健康状态不是实时全局轮询**：`refreshHealth` 只在启动、手动点健康 pill、服务页重试、维护恢复等时机调用；`onHealthUnavailable` 钩子被赋值但 `ApiClient.#notifyFailure` 从没调用（只有 `onUnauthorized`）。普通页面接口的 503/超时不会自动把 topbar 切到不可用，`handlePageError` 只在页面渲染阶段捕获 `unavailable`。需要时请显式 `refreshHealth()` 或把健康事件纳入 API 失败处理。
6. **事件预留但无监听**：`DATA_INVALIDATED` 目前没人消费（写操作成功已经 `cache.clear()`；页面需要自己重读）；`TASK_UPDATED` 仅任务抽屉监听。不要假设事件会自动更新 UI。
7. **图表工厂/标签**：`buildLineOption`、`buildHeatmapOption` 目前无 UI 使用；`createChartCard` 只支持 `bar/pie/table`，没有 `line/heatmap`。`data-write-allow` 标记在 app 的全局拦截里有判断，但目前没有页面使用它（现有维护操作用 `allowInMaintenance` 或 `mode` 判断）。侧栏底部版本号已改为读取注入的 `app.config.version`（浏览器模式回退 `1.1.0`）。
8. **路由元数据的说明字段未参与守卫**：`public/requiresAuth/readOnly/needsSemester` 目前是描述性的；守卫实际按 name/session 判断，写入拦截实际按 `data-write`。新增路由别只填 `readOnly:true` 期待写保护；也不依赖 `needsSemester` 自动处理空学期。
9. **`setup` 只在 pywebview 可用**：浏览器无法做首次初始化；独立前端/独立后端需要预先初始化管理员（独立后端首次运行会生成凭据）。`setup` 路由本身无守卫，页面内部检测桥。
10. **独立前端导出/查看路径**：报表导出由后端生成，文件在后端主机；独立前端页面隐藏“打开所在文件夹”。跨机共享需要自己安排文件传输。
11. **Excel 填写/模板**：模板只有表头（后端约定），没有示例行；语义指南在 `docs/csv-template-guide.md`，不能靠模板自解释。想改模板需同步后端导出格式、guide。CSV 导入只支持 UTF-8；Excel 另存 ANSI 会被前端 TextDecoder 拒绝。
12. **页面样式重复/直接内联**：少量 inline style、重复 CSS 类、部分页面复制了相似逻辑（如导出、下载、筛选）。重构时以实际页面验证为准，切忌“统一改公共组件”未回归各角色。
13. **搜索式下拉是客户端过滤，不是服务端搜索**：v1.1.1 的实体选项由 `fetchAllAdmin`（最多 10×200）一次读取，`searchable-select` 在前 80 个匹配内展示并提示继续输入；若实体数超过约 2000 或需要远程搜索，应先改成后端分页关键词查询。角色/小枚举（如账号角色、状态）仍保留原生控件，这不是遗漏。

## 9. 常见问题排查（前端）

| 现象 | 先看 |
| --- | --- |
| 页面空白/`页面组件尚未实现` | `route.component` 是否在 `page-loader.loaders`；模块是否有 `render`/`exportByComponent` 指定导出；浏览器 console 的 import 失败路径 |
| 路由可进但菜单没有 | `menu.js` 是否添加；`session.canAccess(route)` 是否满足角色/权限；`admin` 组是始终构造后按权限过滤 |
| 点击后 URL 变了但列表没刷新 | 只调了 `ctx.setQuery`；需自己 `load()`/`ctx.refresh()`；或 query 未合并进 list payload |
| 改了数据后旧数据仍出现 | `api.read` 15s 缓存/本地 data 闭包；用 `force:true` 或成功后 `ctx.refresh()`；确认调用不是位于写后立即读但未重取 |
| 表单按钮不动/一直 loading | 看 `openFormDialog` 的 `onSubmit` 是否永远 pending/抛错；`finally` 是否恢复 `submitting`；页面按钮自己的 busy 状态 |
| 401 后没有回登录 | `ApiClient.#notifyFailure` 只对 `kind==="auth"` 调用；检查请求是否绕开 `app.api` 直接 `fetch`（如 raw 请求需自行处理） |
| 维护模式按钮还能点/或应可点的不能点 | 写入控件是否有 `data-write`（默认 form 自动加）；维护专用操作用 `allowInMaintenance:true`/`mode==="combined"` 判断；`guard.canWrite` 以 `state.health` 为准 |
| 桌面版 exe 打不开，日志是 pythonnet `Failed to resolve` | 是否位于 DSH 工作区 Low integrity 目录；复制到普通目录再试；不要先怀疑前端；查看 logs/desktop.log 和 `Zone.CreateFromUrl` |
| 桌面页面能开但数据 404/连不上 | 一体化检查 log 的 `gateway=` 与 `app.config.apiBaseUrl`；独立前端查“服务状态→设置后端地址”/config.json；浏览器 mode 查 `js/config.js` 是否还指向旧地址 |
| ECharts 不显示 | console 查找本地 vendor 404；`ensureEcharts` Promise 是否 reject；ChartCard 是否在 detached node 上即时初始化（代码已有 rAF 保护，不要绕过它）；页面是否没有在 cleanup destroy |
| 深链刷新后返回按钮不对 | `parentName` 是否设置；`PageStack.hydrate` 的 defaultRoot/parent；检查是否有自己的导航覆盖了栈 |
| 新增报告页 admin 地址空白 | 模块是否导出 `renderAdmin`；`page-loader.exportByComponent` 是否包含 `admin-report-<key>`；`config(facade).method` 是否两个 facade 都存在 |

## 10. 文档/源码对应速查

| 想改什么 | 改哪里 | 同时检查 |
| --- | --- | --- |
| 侧栏菜单项/分组 | `frontend/js/menu.js` | `routes.js` 的 name、权限、icon、activeFor |
| 路由守卫/权限 | `frontend/js/routes.js` | `session.canAccess`、后端权限 seed、route map 文档 |
| 新页面 | `pages/...`、`page-loader.js`、`routes.js`、`menu.js` | 文档/清单/权限 |
| 公共管理列表行为 | `pages/admin/admin-kit.js` | 所有调用 config 的字段/方法/筛选 |
| 报表行为 | `pages/reporting/report-kit.js` | 各报表 `config`、导出 payload、admin 别名 |
| 弹窗/表单行为 | `components/form-panel.js`、`core/overlay.js`、`confirm-dialog.js` | 所有表单/维护模式标记 |
| API 请求/缓存/幂等 | `core/api-client.js`、`core/cache.js`、`core/idempotency.js` | 页面 `force`、scope/key、写后刷新 |
| 会话/当前学期/主题 | `app.js`、`core/session.js` | 顶栏/侧栏事件、退出/切学期清理 |
| 桌面保存/定位/维护/后端地址 | `core/desktop.js`、`pages/system/backups.js`、`pages/system/full-states.js`、`pages/auth/setup.js`、`desktop/bridge.py` | 浏览器退化、`config.mode`、重建/重启 |
| 静态服务/配置注入 | `desktop/static_server.py`、`desktop/main.py`、`desktop/frontend_main.py` | `/js/config.js` key、MIME、docs |
| 前端测试/验收 | 本文 §8；如需补自动化测试先选型 | 禁止把外部环境覆盖脚本当默认启动验收 |
