# 前端架构与运行原理

本文讲“为什么这样组织、请求怎样流动、页面什么时候加载和销毁”；逐文件职责见 [前端模块清单](frontend-modules.md)，路由见 [路由与权限总表](frontend-route-map.md)。

## 1. 设计定位

- **无构建前端**：原生 HTML + CSS + ES Modules，浏览器或 WebView2（Chromium）直接加载。没有 npm 依赖、JSX、TypeScript、CSS Modules、Vite/Webpack；修改文件后刷新即可。
- **静态壳 + 动态页面**：`index.html` 只放最小 DOM 骨架；`app.js` 启动后按 hash 路由动态 `import()` 页面模块。
- **单例编排**：`window.academicApp = new AcademicApp()`，集中管理会话、路由、页面栈、全局健康/维护状态、主题/密度。页面不自己创建应用实例。
- **元数据驱动重复工作**：路由元数据驱动守卫、标题、菜单和懒加载；后台列表页由 `admin-kit.js` 的 `renderAdminList(config)` 驱动；报表页由 `report-kit.js` 的 `renderReportPage(ctx, config)` 驱动。
- **服务端权威**：所有数据来自 HTTP facade；菜单/守卫/按钮只是 UX。真正的授权、业务规则、审计在后端服务中执行。
- **离线自包含**：图表库从 `frontend/assets/vendor/echarts/echarts.min.js` 按需加载，不访问 CDN；其余 CSS/SVG 图标都内置。

代码基线为 v1.2.0 的 `frontend/`（含 v1.1.0 的 AI 总结、教室预约、行政班课程分配、ZIP 批量导入，v1.1.1 的教师学院外键与搜索式实体选择，以及 v1.2.0 的应用内 AI 服务配置页）。当前没有前端构建产物目录：`frontend/` 本身就是运行时资源。

## 2. 分层与依赖方向

```text
                    ┌──────────────────────── desktop/（Python）
                    │ LocalStaticServer 注入 /js/config.js
                    │ pywebview js_api → window.pywebview.api
                    └──────────────────┬───────────────
                                       │ HTTP（static + JSON / CSV）
┌──────────────────────────────────────▼────────────────────────────────┐
│ frontend/index.html   +   js/config.js                               │
│   └─ js/app.js  AcademicApp（应用编排、全局状态、启动、路由、弹层）    │
│       ├─ js/routes.js ─ js/core/router.js / guard.js / page-stack.js │
│       ├─ js/menu.js → components/sidebar.js                          │
│       ├─ js/core/api-client.js → HTTP JSON /health /api/...          │
│       │     ├─ core/session.js、cache.js、idempotency.js、events.js  │
│       │     └─ core/error-mapper.js                                  │
│       ├─ components/app-shell.js → sidebar.js / topbar.js            │
│       ├─ core/task-center.js（全局任务抽屉）                          │
│       └─ page-loader.js → pages/**/render(ctx)                      │
│             ├─ components/*、charts/*、core/dom.js、formatter.js     │
│             ├─ pages/admin/admin-kit.js（管理列表页工具）             │
│             └─ pages/reporting/report-kit.js（报表页工具）           │
└──────────────────────────────────────────────────────────────────────┘
                                       │ POST /api/{facade}/{method}
                                       ▼
                  academic_http 网关 → academic_backend Facade → WKGDB
```

允许的依赖方向：页面 → 工具/组件/core；core 不反向 import 页面或 components（例外：`task-center.js` import 了 `components/icon.js`、`components/toast.js` 等纯展示函数，属于现有耦合）。`routes.js` 只存元数据，不 import 页面；实际 import 都在 `page-loader.js`。

## 3. 三种运行模式与配置注入

| 模式 | `mode` | 入口 | 谁启动网关 | `apiBaseUrl` 来源 |
| --- | --- | --- | --- | --- |
| 浏览器开发 / 普通浏览器访问 | `browser` | 任意静态服务器托管 `frontend/` | 外部启动（通常 8080） | `frontend/js/config.js` |
| 一体化桌面版 | `combined` | `desktop/main.py` → `AcademicManagementSystem.exe` | 入口自身（`BackendRuntime`，随机回环端口） | 静态服务器注入 |
| 独立前端桌面壳 | `frontend` | `desktop/frontend_main.py` → `AcademicFrontend.exe` | 外部独立后端（独立 backend exe 或源码） | `ConfigStore`（`config.json` 的 `api_url`；可被 `--api-url` / 环境变量覆盖，服务状态页也能设置） |

浏览器模式读取 [frontend/js/config.js](../../../frontend/js/config.js) 设置的全局对象：

```js
window.__ACADEMIC_CONFIG__ = {
  apiBaseUrl: "http://127.0.0.1:8080",
  mode: "browser",
  bootstrapRequired: false,
  preferences: { theme: "light", density: "normal" },
};
```

桌面模式由 [desktop/static_server.py](../../../desktop/static_server.py) 在内存中回答 `GET /js/config.js`（同时兼容 `/config.js`）；请求 `/` 时返回 `index.html`。注入对象：

| 键 | 含义 | 使用方 |
| --- | --- | --- |
| `apiBaseUrl` | 真实后端根地址；一体化是随机端口 | `AcademicApp` 构造 `ApiClient` |
| `mode` | `browser` / `combined` / `frontend` | 桌面桥能力判断、报表“打开所在文件夹”、后端地址设置等 |
| `desktop` | 桌面入口注入 `true` | 诊断/模式识别（`mode` 是主要依据） |
| `bootstrapRequired` | 一体化首次初始化是否为真 | `app.boot()` 重定向 `#/setup` |
| `preferences` | 主题/密度默认值（来自 Python `ConfigStore`） | `app.applyPreferences()`；之后由 localStorage 覆盖 |
| `version` | `APP_VERSION`（桌面） | 可做诊断；侧栏底部读取此值，浏览器模式未注入时回退 `1.2.0` |

**注入不在 HTML 里写死**：`index.html` 固定引用 `js/config.js`，静态服务器拦截该路径并从 `config_provider` 实时生成，所以独立前端修改后端地址后不需要重新打包。

桌面静态服务器要点：

- 只绑定 `127.0.0.1` 的随机端口；启动后把实际 URL 传给 `webview.create_window`。
- 仅托管 `frontend/`，对请求路径 `resolve()` 后检查必须位于前端目录内（防目录穿越）。
- `/__desktop_ping` 返回 `{"ok":true}`，供启动/测试探活。
- 配置响应带 `Cache-Control: no-store`；文件类型有显式 MIME 映射（html/js/css/json/svg/png/字体等）。
- `stop()` 关闭服务线程；入口 `finally` 中与后端 runtime 一起清理。

## 4. 启动链路

```text
index.html
 ├─ 加载 6 个 CSS（tokens → base → layout → components → pages → themes）
 ├─ #app 内显示 boot-screen，另有 #overlay-root、#toast-root
 ├─ 加载 js/config.js
 └─ <script type="module" src="js/app.js">
      └─ new AcademicApp()
           ├─ 读取 window.__ACADEMIC_CONFIG__
           ├─ new ApiClient / Router / Guard / PageStack / CatalogStore / TaskCenter / IdempotencyVault
           ├─ bindGlobalEvents()
           └─ app.init()
                ├─ applyPreferences() → <html data-theme data-density>
                ├─ boot()
                │   ├─ router.start()（popstate/hashchange）
                │   ├─ refreshHealth() → GET /health（4s timeout）
                │   │   ├─ 不健康 → #/service（不显示主壳）
                │   │   ├─ config.bootstrapRequired → #/setup（不显示主壳）
                │   │   ├─ 有 sessionStorage token → restoreSession()
                │   │   │    ├─ auth.current_user + auth.get_permissions
                │   │   │    ├─ admin.get_current_semester（尽力）
                │   │   │    └─ catalog.load()（GET /api/routes，尽力）
                │   │   ├─ 无 hash/根路径 → guard.defaultRouteName(session)：dashboard 或 login
                │   │   └─ handleRoute(当前路由)
                │   └─ finally state.booted = true
                └─ 启动失败 → health=unavailable、清本地会话、跳 #/service
```

关键分叉：

- **服务不可用**：直接 `history.replaceState` 到 `#/service`，不创建 shell；服务页有“重新检测”按钮调用 `retryFromService()`。
- **首次初始化**：一体化桌面入口根据 Python `config.json` 的 `admin_initialized` 注入 `bootstrapRequired`；为 true 时只有 `#/setup` 可进入。`setup` 不调后台 API，而是调用桥的 `initialize_admin`（见 §10）。独立前端和浏览器模式没有这个桥，需先通过独立后端命令/环境变量初始化管理员。
- **已登录恢复**：`SessionStore` 从 `sessionStorage["academic.session.v1"]` 读回 token+user；随后校验 `current_user`/`get_permissions`，失败分类处理（401 清会话、网络不可达去服务页）。
- **无当前学期**：`loadCurrentSemester` 若因权限失败会被吞掉（返回 null）；后端已承诺所有已登录角色可以读取当前学期上下文。不要在该处重新引入仅管理员可用的调用。

## 5. 路由、守卫、页面栈

### 5.1 路由元数据

`frontend/js/routes.js` 导出 `routes` 与 `routeByName`。一条路由的结构：

```js
{
  name: "admin.courses",              // 路由名，navigate 的 key，全局唯一
  path: "/admin/courses",             // location.hash 路径，可有 :param
  title: "课程与先修",                // 顶栏标题、标签页标题后缀
  layout: "shell",                    // "auth" | "full" | "shell"
  component: "admin-courses",         // page-loader 的 loader key
  public: false,
  requiresAuth: true,                 // 注意：Guard 实际只按 name 的白名单和 session 判断
  roles: ["..."],                     // 任意一个角色（any-of）
  permissions: ["..."],               // 必须全部拥有（all-of）
  anyPermissions: ["..."],            // 至少一个（any-of）
  readOnly: true,                     // 元数据，不参与写入拦截；写入靠 data-write
  needsSemester: true,                // 元数据，页面需自己处理“无当前学期”
  facade: "admin",
  parentName: "admin.offerings",      // 深链/返回时的父页面，仅用于 PageStack
}
```

注意：`public` / `requiresAuth` / `readOnly` / `needsSemester` 目前在 `Guard` 中没有直接读取（`Guard` 按名称与 `session` 判断），不要仅依赖这些字段实现授权或禁用写操作。

现有 70 条：`auth` 3（login/register/setup）、`full` 3（service/forbidden/not-found）、`shell` 64。完整表见 [路由与权限总表](frontend-route-map.md)。

### 5.2 匹配与导航

- Hash 路由，`#/path?query`。`Router.match()` 默认读 `window.location.hash`，拆掉 `#`、按 `?` 拆查询；`URLSearchParams` 解析，空值丢弃；数组查询用逗号连接（见 `appendQuery`）。
- 路径静态段数量相同时，**静态段多的路由优先**；`normalizePath` 去掉尾部 `/`；`build(name, params, query)` 会按 `:name` 替换并对参数编码，缺参数时报错。
- `Router` 仅负责 `history.pushState/replaceState` 和监听 `popstate`/`hashchange`；`popstate` 与 `hashchange` 在一次操作可能都触发，通过 `_lastHref` 去重。
- `App.navigate(name, params, query, { mode, replaceHistory })`：
  - `mode: "push"`（默认）：在 `PageStack` 里新增节点（仅 shell 路由；相同 name+params 的连续 push 会替换当前节点）；
  - `mode: "replace"`：替换栈顶节点或整页；
  - `mode: "reset"`：栈只保留一个节点（用于跳工作台、切学期等）；
  - `layout !== "shell"` 的 auth/full 路由会清空页面栈并销毁 shell。
- 页面上下文 `ctx`：

| 字段 | 作用 |
| --- | --- |
| `app` | `AcademicApp` 单例 |
| `route` / `params` / `query` | 当前路由与解析后的参数 |
| `node` | 当前 `PageStack` 节点：`name/params/query/scrollTop/state/virtual`；`node.state` 适合页面内部临时状态（切换 tab、保留视图选择） |
| `navigate(name, params, query, options)` | push 到新页面（默认） |
| `replace(...)` / `reset(...)` | 替换/清空当前栈导航 |
| `back()` | 弹栈；根节点时回工作台 |
| `setQuery(nextQuery)` | 更新当前节点 query 并 `router.replace` 当前 URL（**不触发重新渲染**，页面自己重新加载数据） |
| `onCleanup(fn)` | 页面离开时执行（清 interval、destroy chart、取消监听） |
| `refresh()` | 重新渲染栈顶页面，保留原路由与滚动位置（`restoreScroll:false`） |

### 5.3 守卫

`frontend/js/core/guard.js` 规则：

1. `service / not-found / forbidden / setup` 永远允许。
2. `login / register`：已登录则重定向 `dashboard`，未登录允许。
3. 其他路由：未登录 → `login`；已登录但 `!session.canAccess(route)` → `forbidden`。
4. `session.canAccess(route)`：`roles` 任一满足；`permissions` 全部满足；`anyPermissions` 任一满足；三组都存在时要同时满足。
5. `session.hasPermission(code)` 的特殊规则：拥有 `admin` **角色** 或 `admin.all` 权限就视为拥有所有权限；空 code 视为拥有。`hasAnyRole([])` / `hasAnyPermission([])` 返回 true（无约束）。

守卫是导航前检查。无权限进入的页面不会渲染；但任何页面里直接调后端仍可能得到 403，`mapError` 会转换为可读提示。

### 5.4 页面栈与深链

`frontend/js/core/page-stack.js`：

- 栈节点为 `{ name, route, title, params, query, scrollTop, state }`；默认最大深度 10（超过时保留根与最近两层）。
- `navigate(push)` 增加节点，`app.back()` 弹栈并恢复上一节点；`history.back()` 由浏览器触发 `popstate/hashchange → onExternalRoute → handleRoute`。
- 直接进入带 `parentName` 的深链（例如 `#/admin/offerings/3`）时，`PageStack.hydrate` 会放入「工作台 → 父页面 → 当前页」虚拟节点（`virtual: true`），所以返回按钮能回到列表而不是只回到工作台。
- 滚动位置保存在节点 `scrollTop`；离开/返回时 `saveScroll()`/`restoreScroll` 处理。页面重渲染时若不恢复则滚到顶部。
- 浏览器前进/后退与 `PageStack.push` 的浏览器历史可能不是一一对应（`replaceHistory` 选项、`setQuery` 使用 replace）。修改导航逻辑前先测“深链打开→返回→前进”和浏览器刷新。

### 5.5 页面加载与错误处理

`frontend/js/page-loader.js`：`loaders[component]` 是显式 map，每个值是 `() => import("./pages/...js")`。`loadPage(route)` 取 `component` 对应模块，再按 `exportByComponent` 选择导出名（默认 `render`）。以下组件的导出名特殊：

- `full-forbidden` → `renderForbidden`，`full-not-found` → `renderNotFound`，`full-service` → `renderServiceUnavailable`（同一个 `pages/system/full-states.js`）。
- `admin-report-*` → `renderAdmin`；同一报表模块导出普通 `render`（reporting facade）与 `renderAdmin`（admin facade）。非 `reporting` 的 `reporting-export-tasks` 及其 admin 别名使用 `export-tasks.js` 的 `render`。

**没有约定式自动发现**：只新增 `pages/foo.js` 不会被加载；必须同时有路由、loader 的 component key 和导出。否则会抛“页面组件尚未实现/缺少渲染函数”，显示错误面板。

`app.renderPage/ renderFullPage` 的并发处理：

- 每次渲染自增 `pageToken`；等待动态 import 或页面异步 `render(ctx)` 后若 token 已变，丢弃结果，避免旧页面覆盖新页面。
- 渲染前在 shell 的 `#page-content` 放 `pageSkeleton()`；成功后 `replaceChildren(result)`；同时设置 `document.title = "{route.title} · 学业管理系统"`。
- `handlePageError`：
  - `auth` 错误直接忽略（`ApiClient` 已触发 `onUnauthorized` 全局登出）；
  - `permission` → `#/forbidden`；`not_found` → `#/not-found`；`unavailable` → 设置 health 不可用并去 `#/service`；
  - 其他 → `renderErrorPanel` + 重试 + 返回工作台按钮。
- 全屏 auth/full 页面由 `renderFullPage` 直接替换 `#app`，**先销毁 shell、清理页面**；再回到 shell 路由时重建 shell。
- 页面离开时 `cleanupPage()` 逆序？实际按数组顺序调用 `onCleanup` 注册的回调；回调里的异常被 `console.warn` 吞掉，不会阻塞导航。

<a id="api-layer"></a>

## 6. API 与数据层

### 6.1 调用形式

`frontend/js/core/api-client.js`：

```js
// 查询：默认带 15s 内存缓存，写操作会清空全部缓存
const page = await app.api.read("admin", "list_students", { page: { page: 1, page_size: 10 } });
// 写入 / 需要强一致：不走缓存；成功后清缓存并 emit DATA_INVALIDATED
const result = await app.api.call("admin", "create_student", payload);
// 绕过缓存强制读
await app.api.read("teacher", "timetable", {}, { force: true });
```

- JSON Facade 固定 `POST {apiBaseUrl}/api/{facade}/{method}`，请求/响应 UTF-8 JSON，`Content-Type: application/json; charset=utf-8`。
- 成功信封：`{"ok":true,"data": ...}`；`#parseResponse` 返回 `data`。失败信封：`{"ok":false,"error":{"code","message","details":{...}}}`；HTTP 错误/非 JSON 也会转成 `ApiError`。
- `ApiClient.get(path)` 只用于 `GET /health`（4s）与 `GET /api/routes`（8s）；其它查询也用 POST facade（便于统一 DTO）。默认 `call/read` 20s，`csvDownload` 30s。
- 公开接口白名单：`auth.login`、`auth.submit_registration`。这些不携带 `Authorization` 头（即便旧 token 还在）。其它接口只要 `session.token` 存在就带 `Bearer`。
- `api.call` 第四参数可传 `{ idempotencyKey, timeoutMs, signal }`；`signal` 被取消会抛 `ApiError(kind:"unknown", code:"ABORTED")`。页面当前主要是表单提交，通常不用 signal。
- `call` 成功后的缓存策略由 `#isReadOperation(method)` 决定（正则前缀）：`list_`, `get_`, `current_`, `profile`, `affiliation`, `timetable`, `available_*`, `selected_*`, `grades`, `roster`, `grade_statistics`, `class_grade_statistics`, `class_report`, `warning_students`, `scholarship_candidates`, `health`, `recovery_state`, `export_report`, `export_csv`。**名字不匹配的只读方法会被当写操作清缓存**（不会出错，只是多丢缓存）；新接口命名请遵守该约定，或显式改用 `read`/调整正则。

### 6.2 缓存与失效

- `core/cache.js`：`Map[key, {value, expiresAt}]`；key 为 `facade.method + 稳定序列化(payload)`。`read` 默认 TTL 15s，`force: true` 绕过；`cache.clear()` 清全部。内存缓存不跨刷新/不写 localStorage。
- 任何非读 `call` 成功、任何 `csvUpload` 成功都会 `cache.clear()` 并 `events.emit(EVENTS.DATA_INVALIDATED, ...)`。**目前没有任何监听者**（事件为将来预留），所以不要假设有页面会因该事件自动刷新；页面通常通过自己的 `ctx.refresh()`/重新 `load` 刷新。
- 切换当前学期：`app.openSemesterSwitcher` 成功后清 `cache` 与 `idempotency`、清所有页面节点 `state` 并重置到工作台；切换前会检查 `teaching.semester.manage` 权限。切换后的页面应重新读当前学期（`session.setSemester` 会 emit `SEMESTER_CHANGED`）。
- 退出/401 清空：`session.clear()`、`cache.clear()`、`idempotency.clearAll()`、关弹层、任务中心、页面栈、shell；跳 login。

### 6.3 幂等

`IDEMPOTENT_METHODS`（`api-client.js`）必须与 `idempotency.js` 的 `KEYED_OPERATIONS` 一致，现包括：

`student.enroll`, `student.drop`, `teacher.enter_grades`, `teacher.submit_grades`, `teacher.request_grade_change`, `admin.lock_grades`, `admin.publish_grades`, `admin.review_registration`, `admin.review_role_request`, `admin.review_grade_change`

使用方式（页面里的既有模式）：

```js
const scope = `${offeringId}`; // 或学生/申请 id；同一次操作重试要相同 scope
const key = app.idempotency.keyFor("student", "enroll", scope);
try {
  const result = await app.api.call("student", "enroll", payload, { idempotencyKey: key });
  app.idempotency.clear("student", "enroll", scope); // 成功后清除，下一次是新的操作
} catch (error) {
  // 失败时保留 key；同 scope 重试复用同一个 key，后端据此识别重复请求
}
```

- `ApiClient` 只在调用参数传了 `idempotencyKey` 且该方法在白名单里时，才把它合并进 JSON body（不覆盖已有的 `idempotency_key`）。
- scope 必须稳定标识同一次业务动作（如 offering id/学生 id/申请 id）。成功后要 `clear`；不 clear 会把后续同一 scope 的新操作误认为同一请求，可能收到 `IDEMPOTENCY_CONFLICT`。
- 完整幂等/业务约束在后端；前端只保证网络重试不产生重复；见 `docs/http-api.md`。

### 6.4 错误映射

`core/error-mapper.js`：`ApiError` 字段 `message,status,code,details,kind,operation,cause`；`kindForStatus`：

| HTTP / code | kind |
| --- | --- |
| 400 | validation |
| 401 | auth |
| 403 | permission |
| 404 | not_found |
| 405 | method |
| 409（或 code `IDEMPOTENCY_CONFLICT`） | conflict / idempotency_conflict |
| 413 / 415 | too_large / media |
| 422 | business |
| 503 | unavailable |
| ≥500 | server |
| fetch 失败/超时 | network / timeout |
| 200 但非 ok 信封/非 JSON | invalid_response |

`mapError` 返回 `{kind,title,message,hint,detail,code,status,retryable}`，页面/表单用它展示中文标题 + 后端 `message`。`retryable` 包含 network/timeout/server/unavailable。

`api.#notifyFailure` 目前**只触发 `onUnauthorized`**（auth kind）；`onHealthUnavailable` 虽在 `app.js` 赋值，但 API 客户端没有调用它，当前是未接线钩子。健康状态的实际刷新点是：启动 `refreshHealth()`、顶栏健康按钮点击、服务页重试、备份/维护操作恢复；页面 `handlePageError` 遇到 `unavailable` 也会把 health 设为不可用并跳服务页。不要把“接口失败自动更新顶栏健康”当作已存在功能。

## 7. 会话、主题与全局状态

### 7.1 `SessionStore`（`core/session.js`）

单例 `session`，字段均私有并有 getter：

| 字段 | 来源 | 持久化 |
| --- | --- | --- |
| `token`、`user` | `auth.login` 返回 / `auth.current_user` | `sessionStorage["academic.session.v1"]`（仅 token+user） |
| `user.roles`、`user.permissions` | login / `auth.get_permissions` | 随 user 写 sessionStorage |
| `semester` | `admin.get_current_semester`（backend 对所有已登录角色开放） | 否，刷新后重新取 |
| `health` | `app.state.health` / `session.setHealth` | 否 |
| `catalog` | `GET /api/routes` 的能力目录 | 否 |

`setLogin` → `setUser`/`setPermissions` → `setSemester` 是登录流程；分别 emit `SESSION_CHANGED` / `PERMISSION_CHANGED` / `SEMESTER_CHANGED`。`primaryRole` 的优先级是 `admin > teacher > counselor > student > roles[0]`；多角色用户的**工作台内容**只按这个主角色显示（`dashboard.js`），但侧栏按所有角色展示。`hasPermission` 对 `admin` 角色全放行；后端才是最终授权。

`localStorage`（持久偏好，桌面版保存在 pywebview storage 目录的 localStorage 中）：

- `academic.theme`：`light` / `dark`（默认由 config.preferences 提供）
- `academic.density`：`normal` / `compact`
- `academic.nav.groups.v1`：管理侧栏展开的分组 key 列表

`sessionStorage`：`academic.session.v1`。`full-states.js` 的设置后端地址成功前还会手动移除该键；正常退出由 `app.clearLocalSession` 处理。

### 7.2 主题、密度与偏好

- `applyPreferences`：localStorage 优先级高于后端注入的 `config.preferences`；设置 `document.documentElement.dataset.theme` 与 `dataset.density`。
- `toggleTheme` 会更新 DOM、写 localStorage、调用 `window.pywebview?.api?.set_preferences?.({theme,density})`（桌面持久化），然后 `events.emit(THEME_CHANGED)` 并刷新 shell。图表卡监听该事件重绘，所以图表配色/文字颜色跟随主题。
- `toggleDensity` 只局部更新（不 emit THEME_CHANGED），同时持久化。
- CSS 中主题变量在 `themes.css`：`html[data-theme="dark"]` 覆盖 tokens，`html[data-density="compact"]` 缩小间距/字号；`layout.css` 有 `prefers-reduced-motion: reduce` 规则。

### 7.3 健康与维护状态

- `app.state.health` 形状：`{overall: "checking"|"ok"|"degraded"|"unavailable"|"maintenance", details, data, error, updatedAt}`。`refreshHealth()` 从 `GET /health` 的 `status` 映射：`ok→ok`, `degraded→degraded`, 其他→unavailable；不可达→unavailable 并记录 mapError。
- `app.setDesktopMaintenance(true)`：设 `state.desktopMaintenance` 并把 health 设 `overall:"maintenance"`；`false` 且未 skipRefresh 时调用 `refreshHealth`。`app.isWritable()` → `guard.canWrite(state.health)`：无 health 允许；health 不 ok 则不可写。
- 全局事件捕获（`app.bindGlobalEvents`）在 click capture 阶段拦截 `[data-write]` 控件（`[data-write-allow]` 可豁免）；health 不是 ok 时阻止事件并 `toast.warning("当前不可写", ...)`。所以新增的写操作按钮/表单提交按钮必须加 `data-write`（`openFormDialog` 默认自动给提交按钮加，`allowInMaintenance:true` 则不加），否则维护模式下仍会尝试提交。`openFormDialog` 的 `allowInMaintenance` 实际仅控制该标记。
- 维护模式日常入口：`system.backups` 页面在 combined+pywebview 且桥含 `stop_database/start_database/get_desktop_state` 时显示“停止数据库进入维护模式/启动本地数据库”。停止后 `app.setDesktopMaintenance(true,{skipRefresh:true})`，页面继续显示；启动成功后 `setDesktopMaintenance(false)` 刷新 health。页面加载时会调用 `get_desktop_state()` 同步已有维护状态，并对 `desktopState.maintenance`、`database_running` 做按钮启用判断。
- `system.full-states.js` 的 service 页：若 `config.mode === "frontend"` 且 pywebview 有 `set_api_url`，显示“设置后端地址”弹窗；保存后 `window.location.reload()`。浏览器模式不显示该入口。

## 8. 事件总线与任务中心

`core/events.js`：`on/once/off/emit`；各 listener 异常只 `console.error`，不影响其它监听者。事件名：

- `SESSION_CHANGED`、`PERMISSION_CHANGED`、`SEMESTER_CHANGED`、`HEALTH_CHANGED`、`THEME_CHANGED`：`app` 监听后 `shell.update()`（topbar/侧栏/横幅）。
- `DATA_INVALIDATED`：API 写成功后发，目前无监听者。
- `TASK_UPDATED`：任务中心刷新/报表导出后发；当前只有 `TaskCenter` 自己监听并 silent refresh（页面标题写“每 15 秒刷新”，实际 `setInterval` 为 15000ms）。`common/tasks.js` 自己 20s 轮询，不订阅该事件。

`core/task-center.js`：

- `TaskCenter` 是 overlay 抽屉（不是页面栈），由顶栏收件箱按钮或 `app.taskCenter.open()` 打开。
- 读取权限（`taskPermissions(session)`）：`recovery` 需 `system.health.view`；`exports` 需 `system.export.manage`；`cleanups` 需 `system.cleanup.manage`；`backups` 需 `admin` 角色。
- `loadTaskCenterData(app)` 并行为这些区段请求：`system.recovery_state`、`system.list_export_tasks`（page1/size10）、`system.list_backups`、`system.list_cleanup_batches`（page1/size10）；单区段失败进 `errors`，不阻塞整个抽屉。`renderTaskSections(data)` 是共用渲染函数（`pages/common/tasks.js` 也用它）。
- `TaskCenter.open()` 注册 `TASK_UPDATED` 监听并 15s interval；`close()` 清 timer/取消监听。退出/401 时 `app` 调用 `taskCenter.close()`。

## 9. UI 渲染、弹层与表单

### 9.1 模板与转义

`core/dom.js`：

- ``html`...` `` 标签模板把插值转义后拼接；返回值是 `SafeHtml`，可嵌套；数组会逐项渲染，`false/true/null/undefined` 为空。`raw(value)` 标记可信 HTML（只有应用自造/已经过 `renderHtml` 的字符串才用）；**用户数据/后端返回值绝不包 `raw`**。
- `renderHtml(x)` 获取字符串；`el(markup)` 用 `<template>` 取首个元素；`qs/qsa` 查询；`on(root,event,selector,handler)` 事件委托；`debounce`、`uid`、`nextFrame`、`scrollIntoViewIfNeeded`。
- 页面写法：`root.innerHTML = renderHtml(html`...`)`，然后 `root.querySelector(...).addEventListener(...)`；动态列表若用 `innerHTML` 重组，事件委托通常绑在 `root` 或稳定容器上（如 admin-kit 的 `body` 监听）。

### 9.2 弹层与焦点

`core/overlay.js`：`openOverlay({content, layerClass, backdropClass, closeOnBackdrop, closeOnEscape, onClose, initialFocus})`。所有弹层挂到 `#overlay-root`，按打开顺序入栈：

- 仅最上层响应 Escape；Escape 是否关闭由 `closeOnEscape` 决定。
- Tab 焦点在层内循环；关闭后尽量恢复之前焦点。
- 点击 `[data-overlay-close]` 或 backdrop（`data-overlay-backdrop`）可关；`onClose(reason)` 回调。
- `closeAllOverlays(reason)` 用于登出/401。
- `confirmAction`（`components/confirm-dialog.js`）基于 overlay，返回 `{reason}` 或 `null`；危险操作使用，可选择要求填写原因。

### 9.3 表单

`components/form-panel.js` 的 `openFormDialog`：

- 返回 Promise：成功时 resolve `onSubmit` 的返回值（过滤 `null`→null）；取消/关闭 resolve `null`。
- `fields` 为元数据数组：`section`（标题分隔）、`text/email/tel/date/textarea/select/number/decimal/checkbox/checkboxes/hidden` 等；支持 `required`、`default`、`placeholder`、`min/max`、`step`、`options`（函数或数组）、`help`、`span:"all"`、`disabled`、`visible`、`nullOnEmpty`、`sendEmpty`、`trim`、`valueType`、`pattern`、`patternMessage`、`validate`、`requiredMessage`、`stringify`。`select`/`checkboxes` 加 `searchable:true` 时走搜索式单选/多选（见 §17.2）；实体现选不要用裸 select 或平铺多选。
- `collectValues(form, fields, initial)`：跳过 section/hidden/disabled/visible:false；checkbox 未选中不放入 values（除非 bool false？它直接 value 是 Boolean）；空值默认不发送（除 nullOnEmpty/sendEmpty）；数字/整数校验及 min/max；`pattern` 和自定义 `validate(clean,{raw,values,initial})`。表单使用 `novalidate`，由 JS 控校验。
- 提交按钮默认带 `data-write`；`allowInMaintenance:true` 例外（只对已标记为维护时允许的自有操作使用）。`onSubmit` 拥有网络调用；抛错时表单保留、显示错误横幅，提交按钮恢复（同一次 `openFormDialog` 内可重试）。成功后 `overlay.close` 并 resolve 结果。
- 字段错误位置 `[data-error-for="${name}"]`，首个错误自动 focus。

### 9.4 其他组件

见 [前端模块清单 · 通用组件](frontend-modules.md#components)。要点：

- `renderDataTable` 内部对 `column.render` 结果调用 `renderHtml` 后包 `raw`；**渲染函数必须返回 `html` 或 SafeHtml**，否则普通字符串会按 HTML 文本插入（会转义）。若返回普通字符串，它被 `renderHtml` 转义？实际 `renderHtml(value)` 对非 SafeHtml 做 `renderValue` 即 escaped；再 `raw` 使用；所以安全。默认单元格从 `row[key]` 取并转义。行点击不会在点击按钮/链接/输入等交互元素时触发。
- `renderPagination`/`renderTableFooter`：页码控件；`admin-kit` 把 `page` 写入 query 并通过 `ctx.setQuery` 反映 URL。
- `filterBar`：form + `getValues`（去掉空值）；`reset` 清所有 input/select 后触发 `onReset` 或 `onSubmit({})`。
- `toast`：`toast.success/error/warning/info(operationOrError?, message?)` 接受字符串或 ApiError/operation result；`showToast` 直接插入 #toast-root，自动消失。页面写 `toast.operation(result, ...)` 显示操作成功/失败提示。
- `error-state.js`：`renderErrorPanel(error,{onRetry,retryLabel,compact,actions})` 渲染错误标题/消息/hint/详情（details 键值）。
- `empty-state`、`skeleton`、`status-badge`、`kpi-card`、`detail-drawer`、`icon` 直接供页面使用。

### 9.5 图标

`components/icon.js`：`icon(name,size=18,className="")` 返回 `SafeHtml`（内联 SVG，线性、`currentColor`）。`hasIcon(name)` 检查注册表。现有图标是一组键值 path；新增图标必须在同一 map 添加键，**未知名称会回退成 `info` 图标**，不会抛错——所以拼错图标名很容易被忽略，代码审查时要留意。

<a id="desktop-bridge"></a>

## 10. 桌面桥接（pywebview）

Python 侧由 [desktop/shell.py](../../../desktop/shell.py) 创建窗口：`title`、`url`（本地静态服务器地址）、`js_api=bridge`、尺寸（默认 1440×900，最小 1120×720；几何来自 `ConfigStore` 并在窗口关闭时回写）、`text_select=True`、`zoomable=True`、`confirm_close=False`、`background_color="#f4f6fa"`；`webview.start(gui="edgechromium", debug=False, private_mode=False, storage_path=<app_data>/webview)`。`window.events.closing` 持久化 `width/height/x/y`。

### 10.1 暴露给 JS 的方法

JS 侧通过 `globalThis.pywebview?.api`（`core/desktop.js` 的 `desktopApi()`）访问。窗加载时 `window.pywebview` 通常已经存在；首次初始化页和备份页会再次检查对应方法是否存在。方法/返回形态由 `desktop/bridge.py` 定义：

| 方法 | 存在桥 | 作用 / 返回 |
| --- | --- | --- |
| `get_desktop_state()` | 两者 | `{mode:"combined" 或 "frontend", version, database_running?, maintenance?}`（一体化来自 runtime.desktop_state；前端壳只有 mode/version/database_running:null/maintenance:false） |
| `set_preferences(preferences)` | 两者 | 持久化 `theme`/`density` 到 Python config；返回 `{ok:true,preferences}` 或 `{ok:false,message}` |
| `save_text_file(filename, content, fileTypes)` | 两者 | 使用 pywebview SAVE 对话框写 UTF-8 文本（`newline=""`）；成功 `{ok:true,path}`；取消 `{ok:false,cancelled:true}`；失败 `{ok:false,message}` |
| `reveal_file(path)` | 两者 | Windows `explorer.exe /select, <path>`；成功 `{ok:true}`，不存在/失败 `{ok:false,message}` |
| `get_bootstrap_state()` | combined | `{bootstrapRequired, mode, version}` |
| `initialize_admin(username, password, full_name)` | combined | 第一次初始化管理员并持久化标记；已初始化返回 `{ok:false,message:"管理员已经初始化..."}` |
| `stop_database()` | combined | 停止内嵌 WKGDB，成功 `{ok:true,...state}`；保持当前登录会话，前端进入维护模式 |
| `start_database()` | combined | 启动内嵌 WKGDB，返回 `{ok:true,...state}` |
| `get_backend_url()` | frontend | 读取已保存后端 URL（当前前端页面主要用注入的 `apiBaseUrl`） |
| `set_api_url(api_url)` | frontend | 校验 http/https 完整地址（不能含用户名/密码），规范化并保存；返回 `{ok:true,api_url}` 或 `{ok:false,message}` |

注意：`FrontendBridge` 继承 `BaseDesktopBridge`，**没有** `stop_database`/`start_database`/`initialize_admin`；`DesktopBridge` 才有。页面判断能力时应查具体方法，而不是只看 `window.pywebview`。

### 10.2 各页面如何用桥

- `auth/setup.js`：直接 `window.pywebview.api.initialize_admin(...)`；非桌面环境提示“当前不是桌面初始化环境”。成功后 `app.config.bootstrapRequired = false`，replace 到 login。
- `app.persistPreferences()`：`window.pywebview?.api?.set_preferences?.(preferences)`（失败静默）。
- `core/desktop.js`：`saveTextFile` 有桌面 `save_text_file` 就用原生对话框，否则用 `Blob + <a download>` 浏览器下载（返回的 `browser:true,path:null`）；`revealLocalFile` 只在桥有 `reveal_file` 时可用。CSV 导出与报表查看文件夹通过它。
- `system/backups.js`：单独 `desktopApi()` 检查 `stop_database`/`start_database`/`get_desktop_state`；只有 `mode==="combined"` 且三者都有才视为 `desktopAvailable`。用 `get_desktop_state()` 同步维护状态；停止/启动调用后通过 `app.setDesktopMaintenance(...)` 更新全局。
- `system/full-states.js`：独立前端服务不可用页的“设置后端地址”调用 `set_api_url`；成功 `window.location.reload()`。
- `reporting/report-kit.js`：导出成功后，非 frontend 模式且有 `reveal_file` 才显示“打开所在文件夹”。
- `pages/reporting/export-tasks.js` 只在任务详情抽屉里展示 `file_path`；`pages/system/backups.js` 只展示备份路径。当前只有 `reporting/report-kit.js` 的导出成功卡调用 `reveal_file`（且仅非 `frontend` 模式）。

### 10.3 单独前端的后端地址配置链路

`AcademicFrontend.exe --api-url http://host:8080` → `frontend_main.py` 校验并 `store.update({"api_url": raw})` → `LocalStaticServer` 每次请求 `/js/config.js` 时调用 `runtime_config(store)`（`apiBaseUrl` 取 `api_url`）→ 页面 `app.config.apiBaseUrl` → `ApiClient`。窗口“服务状态 → 设置后端地址”则走 `FrontendBridge.set_api_url` 持久化后 `window.location.reload()`，不需要重启进程。源码入口 `python -m desktop.frontend_main --api-url ...` 同路径。

### 10.4 桌面运行环境的坑

- **Low integrity label**：见根 README 与 [维护指南](frontend-work-guide.md)。当发布包放在被 DSH 等设置成 Low integrity 的工作区时，`pythonnet` 的 `Assembly.LoadFrom` 被 .NET 视为 Internet 来源而失败；这在任何前端 JS 运行前就发生，前端无法修复，也不是 `config.js` / 路由问题。用发布 zip 解压到普通目录。
- **打包需要重建**：改 `frontend/` 不会自动更新已构建 exe；`python -m scripts.build_desktop` 会把当前 `frontend/` 作为数据打进 `_internal/frontend`。如果只改文档或 README，无需重新打包。
- **CSP/外网**：前端没有外网请求；图表脚本来自本地资源。桌面静态服务器仅 `127.0.0.1`，没有对公网暴露。pywebview `debug=False`。
- **窗口最小尺寸** 1120×720：窄屏下 CSS 在 1080/900/580 有断点，但桌面窗口本身不能缩到低于 1120。
- **浏览器 vs 桌面差异**：浏览器模式没有 `window.pywebview`；`setup`、桌面维护控制、原生保存/定位、独立前端后端地址设置都不可用（对应代码会明确提示/隐藏）。`mode === "frontend"` 的报表导出文件在后端机器上，因此页面不提供“打开所在文件夹”。

## 11. 图表架构

- `charts/chart-adapter.js`：`ensureEcharts()` 按需给文档追加 `<script src="../../assets/vendor/echarts/echarts.min.js">`（基于 `import.meta.url` 解析），仅一次 Promise；加载失败会清空 `loadingPromise` 以便重试。`chartPalette()` 从 CSS 变量取当前主题主色序列；`chartTextColor()` 按 `data-theme` 给 main/muted/grid/tooltip 颜色；`downloadChartPng(instance, filename)` 用 ECharts `getDataURL` 下载 PNG；`disposeChart(instance)` 安全丢弃实例。
- `charts/chart-registry.js`：纯 option 工厂 `buildBarOption`（普通/横向、格式化、显示数值、max）、`buildPieOption`（普通/环形）、`buildLineOption`、`buildHeatmapOption`（后两个目前无页面调用，是扩展点）。所有工厂每次调用读取主题变量，所以切换主题后重新 `buildOption` 能换色。
- `components/chart-card.js`：`createChartCard({title,subtitle,modes,defaultMode,labels,buildOption,table,onItemClick,empty,...})` 返回 `{element, setMode, refresh, destroy}`。`modes` 只实现 `"bar"`、`"pie"`、`"table"`；某个 mode 缺 table 会被过滤。图表与表格共享同一份 `table.rows`，图表点击 `onItemClick(params, mode)` 用于下钻，不重复请求。`ResizeObserver` 自适应；空数据/加载失败有占位与重试；监听 `THEME_CHANGED` 后重新渲染；`destroy()` 必须由页面 cleanup/重新 draw 调用。旧 chart 实例在重绘前 `disposeChart`。
- 常见组合：`report-kit` 用 `chartSpec.buildOption` + `modes:["bar","table"]`（个别班级页面用 pie）；`dashboard/*` 的 Top/趋势卡片同样用 `createChartCard`。**已知缺口**：`buildLineOption`/`buildHeatmapOption` 未接入任何界面，不是“已有但未文档化”的功能。

## 12. 样式架构

加载顺序（`index.html`）：`tokens.css → base.css → layout.css → components.css → pages.css → themes.css`。后加载覆盖前加载；页面内联 `style` 在少数局部使用（宽度、grid 位置等）。

| 文件 | 职责 |
| --- | --- |
| `tokens.css` | `:root` 的设计令牌：字体、主色/语义色、surface、border、sidebar、圆角、阴影、布局尺寸（sidebar 262px/topbar 68px/content max 1540px）、动效、focus ring |
| `base.css` | reset、typography、基础按钮/表单/滚动条、通用 utility（`flex`, `gap-*`, `muted`, `mono`, `hidden` 等）、动效降级基础；`.stack` 定义在 `layout.css` |
| `layout.css` | boot、auth 布局、app shell、sidebar/topbar、maintenance banner、page scroll、`.stack`、响应式 breakpoints（1120/1080/900/580px）、`prefers-reduced-motion` |
| `components.css` | 可复用组件：按钮、表单、卡片、KPI、hero/quick actions、表格、filter bar、badge/pill、tabs、modal/drawer、toast、empty/error/loading、detail description、chart、progress、task-center 等 |
| `pages.css` | 页面专用：学生选课、课表、成绩录入、admin group cards、reports、system operations 等 |
| `themes.css` | dark 主题变量/覆盖；`html[data-density="compact"]` 紧凑模式覆盖（整份文件约 200 行） |

规则：

- 颜色用 CSS 变量（不要硬编码新的浅色/深色值，除非确实在 `themes.css` 里定义覆盖）。图表颜色读 `--primary` 等变量；新增图表 series 要复用 `chartPalette`。
- 主题由 `html[data-theme]`；密度 `html[data-density]`。不要直接操作 class 替换主题。
- 组件样式通常不 scoped；新增全局类名先搜索是否冲突。页面专用样式优先扩展 `pages.css` 并限定页面根 class/data 属性；少数页面用内联 style（不要扩散）。
- 响应式侧栏：≤1080px 侧栏变为 off-canvas（`app.state.sidebarOpen` + `sidebar-open` class + backdrop），汉堡按钮在 topbar；桌面窗口最小 1120，因此 off-canvas 主要出现在浏览器缩放/窄窗口。

## 13. 数据流小例子

**管理员新建学生**：

1. 路由 `#/admin/students` → `Guard` 检查 `org.student.manage` → `page-loader` 动态载入 `pages/admin/students.js`。
2. `students.js` `render(ctx)`：`fetchAdminOptions` 并行载入 person/major/class 选项（会调用 `admin.list_*`，`api.read` 缓存）→ 调 `renderAdminList(config)`；列表首次加载 `admin.list_students`（带带 query 的 filter 与 `page`）。
3. 点击“新建学生” → `form-panel` 从 config.create.fields 渲染 → 客户端校验并收集 `person_id/student_no/major_id/...` → `app.api.call("admin","create_student",values)` → 成功后 `toast.operation` 并 `ctx.refresh()`（重新渲染整个页面，重新拉选项/列表）。`ApiClient.call` 对非读方法清缓存；后续列表读新数据。
4. 若后端返回 422 业务错误，`openFormDialog` 保留表单并显示横幅；若权限 403 会在 `app.handleActionError` 中以 toast 呈现，不关闭其它状态。

**学生选课（带幂等）**：

1. `pages/student/available-courses.js` 读 `student.available_courses`（`api.read`）。
2. 确认后 `idempotency.keyFor("student","enroll",scope)` → `api.call("student","enroll", payload,{idempotencyKey})`；成功后 `idempotency.clear(...)` + `toast.operation` + 重新加载。
3. 网络超时后用户再次点击：同 scope 取到同一 key（前一次失败未清），后端据 `idempotency_key` 去重。

**报表导出**：

1. `report-kit.renderReportPage` 里 `exportPayload(query, reportCtx)` → `confirmAction` → `app.api.call(config.facade, config.exportMethod, payload)`（实际多为 `export_report`）。
2. 成功后后端返回 task_id/file_path；界面展示导出任务信息和“在任务中心查看”链接；combined 桌面可 `reveal_file` 打开所在文件夹。导出任务列表由 `reporting.exports` / `admin.reports.exports` / `system.exports` 及任务中心读取。

**CSV 文件导入/导出**：见下一节与 [前端模块清单](frontend-modules.md#csv-transfer) 的 csv-transfer 说明。

<a id="csv-frontend"></a>

## 14. CSV 导入导出（近期实现的前端部分）

页面：[frontend/js/pages/admin/csv-transfer.js](../../../frontend/js/pages/admin/csv-transfer.js)；API 客户端：[core/api-client.js](../../../frontend/js/core/api-client.js) 的 `csvDownload` / `csvUpload`；权限：路由 `admin.csv-transfer` 要求 `admin.all`；后端说明：[CSV 批量导入导出](../../csv-import-export.md)、填写者手册：[CSV 模板填写指南](../../csv-template-guide.md)。模块级说明也可看 [前端模块清单](frontend-modules.md#csv-transfer)。

### 14.1 页面状态（单次页面实例）

- `datasets`：来自 `admin.list_csv_datasets`（15 个 DTO：name/title/description/export_columns/import_columns/required_columns）。
- `selected`：当前数据集名；从 `ctx.query.dataset` 恢复，URL 用 `ctx.setQuery({dataset})` 同步。
- `drafts: Map<datasetName, draft>`：每个数据集独立保留 `inputMode:"file"|"paste"`、`mode:"skip_existing"|"fail_existing"`、`fileName/fileSize/fileContent`、`pasteText`、`result`。**仅内存**，刷新/离开页面丢失；每个数据集的上传草稿互不覆盖。
- `busy`：导入/导出进行中的并发锁；禁用重复点击。

### 14.2 导出 / 模板

- “导出数据 CSV”：`admin.export_csv({dataset, template:false})` 返回 `{file_name, content, row_count,...}`（JSON 内容，带 BOM）→ `saveTextFile({filename, content})`：桌面用 pywebview 原生保存，浏览器 Blob 下载。导出 CSV 含 `*_id`、status 等核对列。
- “下载空白模板”：`app.api.csvDownload(dataset, {template:true})` 走 `GET /api/csv/export/{dataset}?template=1`，读 raw `text/csv` + `Content-Disposition` 文件名，返回 `{content,fileName}`；再 `saveTextFile`。客服端在响应无 BOM 时补 `\uFEFF`。空白模板只有表头，语义靠填写指南，不在模板里塞注释行。

### 14.3 导入

1. 文件输入：`accept=".csv,text/csv"`（单文件；不是多文件批量），`arrayBuffer()` 后 `new TextDecoder("utf-8",{fatal:true})` 解码；非 UTF-8 失败 toast，不发送。文件大小若超过 `app.state.health.data.limits.max_request_bytes` 只警告（不阻断后端会再检查）。
2. 粘贴：textarea 内容直接作为 CSV 文本；同一 DP 表单字段与文件模式互斥（`draft.inputMode`）。
3. `mode` 选择：`skip_existing` 或 `fail_existing`（后端两种模式都不更新已有记录）。
4. 确认框（`confirmAction`）列明数据集/输入方式/模式/必填列。
5. 上传文件：`app.api.csvUpload(dataset, content, {mode})` → `POST /api/csv/import/{dataset}?mode=...`，`Content-Type: text/csv; charset=utf-8`，raw body。粘贴：`app.api.call("admin","import_csv",{dataset,content,mode})`（JSON）。两者返回相同的 `CsvImportResultDTO`。
6. 成功/部分成功：`draft.result = result; renderDetail(); result 表下方滚动`。结果卡展示 `total_rows/created_rows/skipped_rows/error_rows`、错误前 1000 条（row/field/message）、`errors_truncated` 提示。**无自动事务回滚**：后端逐行处理，前端不做重试/合并；修错后重新导入整份文件，`skip_existing` 会自动跳过已成功行。
7. `csvUpload` 成功后 `ApiClient` 清空缓存并 emit `DATA_INVALIDATED`；不出全局错误 toast——`handleImport` 在 catch 里 `toast.error(error)`。

### 14.4 限制与扩展点

- 下方的逐数据集面板仍只处理**单个**数据集（文件或粘贴）；15 份模板可分别选择/导入。整包 ZIP 批量导入在页面上方独立的“ZIP 批量导入”卡片中，不再混入 `drafts`，实现见 §16.4。
- 模板下载走 raw GET；完整导出走 JSON `admin.export_csv`。不要混用：CSV 下载接口不会返回 JSON envelope（`csvDownload` 自己解析 raw，错误时用 `#parseResponse` 读 JSON 错误）。
- CSV 文件的大小限制以后端 `/health` 返回的 `limits.max_request_bytes` 为准；默认 1 MB。浏览器 `TextDecoder` 只接受 UTF-8。
- `GET /api/csv/export/{dataset}` 的鉴权仍走 Bearer；`csvDownload` 自己加 Authorized 头，不用 `api.call`，因此不会自动触发 `onUnauthorized`/缓存逻辑（错误会 throw ApiError 由页面 toast 展示）。新增类似 raw 接口时注意补相同语义。

## 16. v1.1.0 新增前端接入

本节是 2026-12-24 新增功能的前端交接补充。后端契约与业务规则仍以 [special-features.md](../../special-features.md)、[CSV 批量导入导出](../../csv-import-export.md) 为准。

### 16.1 AI 总结（共用弹窗 + 只读结果抽屉）

- 共用模块：[frontend/js/pages/common/ai-summary.js](../../../frontend/js/pages/common/ai-summary.js)。导出 `openAiSummaryDialog({app, audience, payload, title, subtitle})` 与 `showAiSummaryResult(result)`。
- 表单用 `openFormDialog`，唯一字段是可选的 `focus` textarea；客户端校验最多 500 字符。提交时调用 `app.api.call(audience, "ai_summary", {...payload, focus?})`。成功后用 `openDrawer` 展示 `summary`，`report_type`、`model`、`generated_at`、`audit_id`；关闭按钮用 `data-overlay-close`。
- `summary` 必须按纯文本展示（`.ai-summary-text` 的 `white-space: pre-wrap`，使用 `html` 标签转义），不能当 Markdown/HTML 插入；这是 AI 生成内容的安全边界。成功后接口写 `ai.summary.generate` 审计。
- 入口（仅角色门面，纯 admin 不能调用）：学生工作台 `data-student-ai-summary`（payload `{}`，后端取当前学期）；教师教学班详情 `data-offering-ai-summary`（`offering_id`）；辅导员班级详情 `data-class-ai-summary`（`class_id` + 当前 `semester_id`，无当前学期先 toast）。
- 默认启用状态为 false，后端返回 503 `SERVICE_UNAVAILABLE`（“AI 总结功能未启用”）；`openFormDialog` 会保留表单并显示错误，不要在前端假装成功。管理员在“系统运维 → AI 服务配置”页填写/保存启用配置后立即生效；`ACADEMIC_AI_*` 环境变量只在数据库无配置时作为首次回退。
- **管理员 AI 服务配置页**：`frontend/js/pages/system/ai-service.js`，路由 `system.ai-service`（`/system/ai-service`，组件 `system-ai-service`，权限 `system.config.manage`，侧栏“系统运维 → AI 服务配置”）。调用 `system.get_ai_config` 显示启停、Base URL、模型、密钥是否已配置、超时/Token/温度、来源和更新时间；编辑弹窗调用 `system.set_ai_config`（API Key 不回显，留空保持，可勾选清除），保存后立即生效；`system.test_ai_config` 测试连接并显示结果。页面不把密钥写入日志/localStorage。
- **桌面 runtime 接线**：`desktop/backend_runtime.py` 手工构造 `AppConfig`（DB/路径），v1.1.0 用 `AppConfig.from_env()` 读取 `ACADEMIC_AI_*` 后 `dataclasses.replace` 合入。应用内 `ai_service_config` 记录优先级高于这些启动环境变量；改这里时不要丢环境回退字段，否则首次启动没有页面配置时 `ai_summary` 会返回“未启用”。

### 16.2 教室预约（三角色共用申请页 + 管理员审核页）

- 申请页：[frontend/js/pages/common/classroom-reservations.js](../../../frontend/js/pages/common/classroom-reservations.js)。三条路由 `student/teacher/counselor.classroom-reservations` 共用 component `classroom-reservations`；页面从 `ctx.route.facade` 取门面（`student`/`teacher`/`counselor`），后端仍会校验账号确实拥有该角色。
- 申请页结构：当前学期 callout（无学期仍可看“我的预约”，但隐藏查询表单）；可用教室查询表单（日期、开始/结束节次 1–20、可选预计用座）→ `available_classrooms`；结果 DataTable 显示容量/已预约/剩余/教学占用，只有 `available` 行可“申请预约”；“我的预约”按状态筛选并分页，`pending/approved` 可取消。
- 申请弹窗 `openFormDialog`：`purpose` 必填 ≤200；`whole_room` 勾选时前端传 `requested_seats=capacity` 并将 `whole_room:true`（整间与容量必须一致）；未勾选时 `requested_seats` 为必填正整数且 ≤ 容量。后端对整间活动执行更严格的独占规则：时段内不能有任何教学任务，也不能有任何 `pending/approved` 预约（即使余座足够也会 `ConflictError`）；前端文案已说明，错误由表单展示。**每次打开弹窗生成一个** `createIdempotencyKey("classroom.reservation")`，同一弹窗重试复用该 key；成功后刷新“我的预约”和当前可用结果。
- 取消用 `confirmAction({requireReason:true, reasonRequired:false})`，调用 `cancel_classroom_reservation`。当前学期由 `session.semester` 提供，缺失时可用 `admin.get_current_semester` 兜底（所有登录角色可读）。
- 管理员审核页：[frontend/js/pages/admin/classroom-reservations.js](../../../frontend/js/pages/admin/classroom-reservations.js)，`renderAdminList`，`list_classroom_reservations`、`review_classroom_reservation(decision:"approved"|"rejected", remark?)`；按钮是行 action，handler 第二参数对象是 `{ctx,reload,getData,button}`（**不是** `api.reload`）；批准/驳回表单成功后必须 `await reload(true)`。行点击打开只读详情抽屉。
- 教学优先：`admin.create_schedule` 的 `OperationResult.data.cancelled_reservations` 是自动取消数量；[schedules.js](../../../frontend/js/pages/admin/schedules.js) 在成功提示中显示“已自动取消 N 条冲突的教室预约”，无冲突时仍走 `toast.operation`。管理员排课冲突检查在后端；前端不要自行计算。

### 16.3 行政班课程分配（管理员）

- [frontend/js/pages/admin/class-course-assignments.js](../../../frontend/js/pages/admin/class-course-assignments.js)，路由 `admin.class-course-assignments`，permission `teaching.offering.manage`。
- `renderAdminList` + `list_class_course_assignments`，筛选 class_id/offering_id/semester_id；头部“分配课程”打开 `openFormDialog`：行政班搜索式单选 + 教学班 `checkboxes`（`searchable:true`，即搜索式多选）必选，payload `{class_id, offering_ids:[...]}` → `assign_class_courses`。
- 选项用 `fetchAllAdmin(ctx, "list_classes")`、`list_offerings` 与 `fetchAdminOptions(ctx, "semesters")` 自行拼：分配弹窗只列 active 班级和未 cancelled/finished 且学期未 archived 的教学班；筛选下拉保留全部以便查历史。`checkboxes` 值是字符串数组，提交时必须转 Number。
- 成功结果 `ClassCourseAssignmentResultDTO` 用 `openDrawer` 展示总量与每个 offering 的 `status`（assigned/existing）、total_students、newly/already/skipped_completed/skipped_other；随后 `reload(true)`。分配是管理端强制预置，不允许从学生页面触发；学生已被后端自动选课。

### 16.4 ZIP 批量 CSV 导入

- API 客户端新增 `ApiClient.csvUploadArchive(archiveArrayBuffer, {mode="skip_existing", timeoutMs=120000})`：`POST ${baseUrl}/api/csv/import-archive?mode=...`，`Content-Type: application/zip`，raw ArrayBuffer body，Bearer 头由方法自己加；统一 envelope 由 `#parseResponse` 解析，成功清缓存并 emit `DATA_INVALIDATED`，失败 `ApiError`。它和 `csvUpload` 一样 **不走** `api.call`，不会自动触发 401 处理（错误由页面 toast）。
- [csv-transfer.js](../../../frontend/js/pages/admin/csv-transfer.js) 新增独立 `archiveState`（fileName/fileSize/fileBytes/mode/result）和页面顶部 `[data-csv-archive-card]`。选择 `.zip` → 读 `file.arrayBuffer()` → 确认 → `app.api.csvUploadArchive`；保留单数据集 `drafts` 的原有文件/粘贴逻辑不动。
- 结果卡 `renderArchiveResult`：总文件数、complete/failed、created/skipped/error、ignored_files、每个 file 的状态（completed / completed_with_errors / failed）、行错误明细（最多展示 20 条/文件）。`files[].result` 在 failed 时为 null，所以必须先判空再读 `created_rows` 等。
- ZIP 不能包含同数据集多个 CSV（整包参数校验失败）、整体 256 条目/单 CSV 解压 16MiB/CSV 总解压 64MiB 上限；HTTP body 还受 health 的 `limits.max_request_bytes` 限制（默认 1MB，文件选择时只警告、后端最终检查）。**非全局事务**，成功前面不回滚；`ignored_files` 只是非 CSV/隐藏/`__MACOSX` 忽略项。页面没有下载“全模板 ZIP”的入口。

### 16.5 图表空态图标修复

- `components/chart-card.js` 的 `renderEmpty()` 原先用 `renderHtml(\`... ${icon("chart",24)} ...\`)`（普通模板字符串）。`renderHtml` 会把普通字符串整体转义，而 `icon()` 的 `SafeHtml` 已被 `.toString()` 成 SVG 文本后再转义，导致空态直接显示 `<svg ...>` 源代码。
- 已改为 `renderHtml(html\`...\`)`。今后向 `renderHtml()` 传模板时必须使用 `html` 标签模板（或传可信 `raw`），否则 `SafeHtml`/图标都会被转义。无成绩图表空态见 `chart-card.js` 的 empty、emptyTitle、emptyDescription 配置；学生工作台“成绩概览”就是该路径。

<a id="searchable-select-architecture"></a>

## 17. v1.1.1：教师学院外键与搜索式实体选择

### 17.1 教师所属学院同步为外键

- 后端 `9d97b9c`（schema 3）把 `teacher.department` 自由文本改为 `teacher.college_id → college.college_id` 外键；旧文本保存在 `legacy_department`，迁移只按学院名称/编码唯一匹配回填。新 DTO：`TeacherDTO.college_id` / `college_name`，`department` 仅为兼容显示别名；`CreateTeacherRequest.college_id`；`TeacherQueryRequest.college_id` 可筛选，关键词也匹配学院名。CSV 的 teachers 列改为 `college_code`。
- [teachers.js](../../../frontend/js/pages/admin/teachers.js)：新增 `collegeOptions = fetchAdminOptions(ctx,"colleges")`；教师列表“所属学院”显示 `row.college_name || row.department || "—"`；新增 `college_id` 搜索式筛选；新建/编辑表单用 `selectField("所属学院","college_id",collegeOptions,{required:false,valueType:"number",searchable:true})`，**不再提交 department 自由文本**。`person_id` 也同时改为搜索式选择。
- 后端 schema 1/2→3 由 `initialize()` 自动迁移；前端不写迁移、不自行把 `department` 文本转 ID。整间活动独占规则见 §16.2；前端只需在可用教室结果/文案中说明并展示后端冲突错误，不自行判定“完全空闲”。

### 17.2 `components/searchable-select.js` 共享搜索式下拉

- 模块导出：`searchableSelectHtml(...)`（渲染触发按钮、隐藏值、菜单/搜索框/options/计数）、`enhanceSearchableSelects(root)`（初始化事件/键盘/定位/隐藏输入，必须在 innerHTML 后调用）、`getSearchableSelectValue(target)`、`resetSearchableSelects(root)`、`setSearchableSelectValues(root, values)`、`closeOpenSearchSelectMenu(restoreFocus)`。
- 单值：根 `.search-select[data-searchable-select][data-name]` 内用 `<input type="hidden" name=... data-search-select-value>` 保存值。多值：同 name 的多个 hidden input，提交仍走 `FormData.getAll`，所以现有 `form-panel.collectValues` 的 `checkboxes` 字符串数组语义和 `valueType:"number"` 转换都不用改。无选择时没有 hidden input，`FormData.get` 为 null，现有必填/空值处理仍生效。
- 搜索匹配：对 option label + `keywords` 做 lower-case，空格分隔的多词 AND 匹配。`fetchAdminOptions` 的 options 现带 `keywords`（由学院/专业/班级/课程/教师/教室/学期等名称+编码等字段拼成）；最多同时显示前 80 个匹配（顶部计数提示继续输入缩小范围）。选项总量仍由 `fetchAllAdmin`（默认 10 页×200）在客户端筛选，不是后端远程搜索。
- 占位：`placeholder` 默认是“请选择/全部xx”，作为空值选项；`placeholder:false` 时不合成空选项。若 `options` 自己包含 `{value:"", label:"暂不指定"}`（如主讲教师、初始班级），空值时触发器显示该 label，点它可清空。多选不用空占位，菜单有“清空已选”按钮。
- 键盘/聚焦：触发器点击或 ArrowDown 打开并聚焦菜单搜索框；输入后 ArrowDown/ArrowUp 移动 active、Enter 选择、Escape 只关下拉（见下）、Tab 关闭并把焦点移到当前触发器前后控件；菜单 mousedown 阻止搜索框失焦。Trigger 带 `aria-haspopup/aria-expanded/aria-controls`，搜索框和 listbox/option 有 role、aria-activedescendant。
- 定位：菜单打开时从 wrapper 移动到 `document.body`，`position:fixed` 根据 trigger rect 在上/下方定位（避免被 `.modal-body` 的 overflow 剪裁；z-index 1300 高于 modal 100），options 区最大约 380px、超出可滚。外部 `pointerdown`、window 非菜单滚动、resize 时关闭。对话框内菜单在 `core/overlay.js` 中 `closeOpenSearchSelectMenu` 优先处理 Escape/关闭 overlay，避免 Esc 一次关整个弹窗；`openOverlay` 初始聚焦也排除 `[data-search-select-query]`。
- 表单接入（`form-panel.js`）：`type:"select", searchable:true` → 搜索式单选；`type:"checkboxes", searchable:true` → 搜索式多选（否则仍是原来的平铺复选框）。`openFormDialog` 在 `openOverlay` 后立即 `enhanceSearchableSelects(overlay.layer)`；`showFieldErrors` 会给 `.search-select` 加 `.is-invalid` 并优先聚焦 trigger（多选无 hidden input 时也能报错）。`form-panel.normalizeOptions` 保留 `keywords`。
- 筛选栏（`filter-bar.js`）：`field.type==="select" && field.searchable` 走搜索式单选；`resetSearchableSelects(form)` 在重置时清除值。报表过滤器重置后还需 `setSearchableSelectValues(form, query)` 恢复默认值（`report-kit.js` 已做，特别是必填的当前学期）。
- 目前标记 `searchable:true` 的引用字段：学院/专业/班级/人员/教师/课程/先修课程/开课学期/教学班（含行政班分配多选）/教室/权限；报告筛选的学期/学院/教师；顶部当前学期切换。纯枚举（状态、性别、星期、评分、角色小列表、清理目标等）继续用原生 `<select>`；不要为它们加 `searchable` 除非确实需要。
- 非 `form-panel` 的工具栏选择（`schedules.js`、`offering-teachers.js` 的“选择教学班”）：用 `searchableSelectHtml({id,name:"offering_id",options,value,allowEmptyOption:false,extraClass:"search-select-inline"})` → `enhanceSearchableSelects(root)` → wrapper 监听 `search-select-change` 并 `getSearchableSelectValue(wrapper)`；不要再用 `.value`/原生 change 读取旧 `<select>`。

### 17.3 新增实体选择的约定

1. 实体引用字段只写 `selectField(..., { searchable: true })` 或字段对象加 `searchable:true`；禁止 native `<select>`、自由文本（如教师学院旧 department）或平铺多选 `checkboxes` 作为新增大实体选择。
2. 多选仍用 `type:"checkboxes"` + `searchable:true`；提交值是字符串数组，数字 ID 在构建 payload 时 `Number(...)`。
3. 任何新容器使用 searchable select 时，插完 HTML 后必须调用 `enhanceSearchableSelects(container)`；普通 `openFormDialog`/`createFilterBar` 已自动调用。
4. 新增/修改筛选重置，如果 onReset 会恢复非空默认值，要同步调用 `setSearchableSelectValues(form, query)`（参考 report-kit）。

## 15. 全局初始化/销毁顺序（修改时别漏）

- 登录成功：`session.setLogin` → `current_user` + `get_permissions` → `loadCurrentSemester` → `catalog.load()`（不 await）→ toast → navigate dashboard (reset, replaceHistory)。若中途失败，`clearLocalSession()` 清空。
- 退出：确认弹窗 → `auth.logout`（失败也继续本地退出）→ `forceLocalLogin`：close overlays → clear session/cache/idempotency → taskCenter.close → stack.clear → pageToken++ → destroyShell → router.replace(login) → handleRoute。
- 401：`handleUnauthorized` 有 400ms 去抖锁；同样清状态并跳 login，提示“登录已失效”。 `app.handlePageError` 对 `auth` 直接 return，避免重复 toast。
- 切换当前学期：确认弹窗选目标 → `admin.set_current_semester` → `admin.get_current_semester` → `session.setSemester` → `cache.clear` + `idempotency.clearAll` + 清每个节点的 `state` → 成功 toast → dashboard（reset, replaceHistory）。这是全局状态重置最完整的参考实现。
- `beforeunload`：保存当前页面滚动到 node、销毁 shell（移除 topbar 的 document click listener 等）；`destroyShell` 也调用 `cleanupPage`。
