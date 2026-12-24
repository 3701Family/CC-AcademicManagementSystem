# 前端交接总览

> 交接范围：`frontend/` 下全部前端代码，以及 `desktop/` 中直接为前端服务的静态服务器、桥接、配置注入和窗口壳。
> 基线：v1.2.0（应用内 AI 服务配置页；v1.1.1 教师所属学院外键 + 全站实体选择器改为搜索式下拉；v1.1.0 已接入 AI 总结、教室预约、行政班课程分配与 ZIP 批量导入）。
> 适用对象：接手维护、测试或二次开发本系统前端的开发人员。

> 目录索引：[开发交接文档目录](../README.md)。本文件是前端/桌面部分的入口。

## 文档地图

| 文档 | 内容 |
| --- | --- |
| [前端架构与运行原理](frontend-architecture.md) | 分层与依赖、三种运行模式、启动链路、路由与守卫、页面栈、API/缓存/幂等、事件、弹层、主题、桌面桥接 |
| [前端模块清单](frontend-modules.md) | 每个入口、core、component、chart、页面、样式与桌面配合模块的职责和 API |
| [路由与权限总表](frontend-route-map.md) | 70 条路由的路径、layout、组件、守卫条件和页面说明 |
| [维护与验收指南](frontend-work-guide.md) | 运行/调试、添加页面与 API 的标准做法、危险区、测试现状、已知限制与待办 |

填表业务文档（给管理员使用，不是开发文档）：[CSV 模板填写指南](../../csv-template-guide.md)、[CSV 批量导入导出](../../csv-import-export.md)。

## 一分钟看懂前端

- **零构建**：原生 HTML + CSS + ES Modules，没有 npm、TypeScript、JSX、打包器或前端模板引擎。改完 JS/CSS 刷新页面即可看到变化（打包桌面版需要重建）。
- **一个应用对象**：`frontend/js/app.js` 创建单例 `AcademicApp`，挂到 `window.academicApp`。它负责启动、会话、路由栈、页面渲染、健康状态、主题和全局操作。
- **路由即元数据**：`js/routes.js` 中的 70 条记录同时决定守卫条件、侧栏可见性、标题、懒加载组件名。`js/menu.js` 只是把路由按角色组织成菜单，不另建权限体系。
- **页面是函数**：每个页面导出 `async render(ctx)`，通过 `ctx.app.api` 调用后端 facade，返回 DOM 根节点。页面没有类、没有组件生命周期；清理逻辑通过 `ctx.onCleanup(fn)` 注册。
- **后端是数据与权限的唯一权威**：前端通过 `POST /api/{facade}/{method}` 调用 JSON Facade；角色的菜单、路由守卫、`data-write` 都是体验层，不能替代后端权限校验。
- **离线与桌面**：图表库本地内置（`frontend/assets/vendor/echarts/echarts.min.js`）。桌面版由 Python 起一个回环静态服务器，实时把 `/js/config.js` 替换成带真实 API 地址与启动参数的配置；`window.pywebview.api` 提供少量原生能力。

## 30 秒目录

```text
frontend/
  index.html                 唯一 HTML 壳：#app / #overlay-root / #toast-root
  css/                       tokens → base → layout → components → pages → themes
  assets/vendor/echarts/     本地 ECharts（约 1 MB）
  js/
    app.js                   AcademicApp 单例与全局编排
    config.js                浏览器开发时的 window.__ACADEMIC_CONFIG__
routes.js                70 条路由元数据（单一真源）
    menu.js                  由 session 权限过滤的导航菜单
    page-loader.js           路由 component → 动态 import → render 函数
    core/                    15 个基础设施模块（API、Session、Router、Guard…）
    components/              18 个通用 UI / 布局组件（含搜索式实体选择）
    charts/                  2 个图表模块（加载器/主题适配 + option 工厂）
pages/                   67 个页面与页面工具模块（按角色分目录）
desktop/
  static_server.py           本地回环静态服务器 + 配置注入
  bridge.py                  pywebview js_api：保存/定位文件、偏好、管理员初始化、维护控制、后端地址
  shell.py                   pywebview 窗口生命周期、尺寸持久化
  main.py / frontend_main.py 两种桌面启动入口（注入的配置不同）
```

规模：除 ECharts 厂商库外，前端有 106 个 JS 模块（约 798 KB）、6 个 CSS 文件（约 82 KB）、1 个 HTML 文件。没有生成代码，所有页面都是手写 DOM + 模板字符串。

## 推荐接手顺序

1. 先读 [架构文档](frontend-architecture.md) 的“启动链路”“路由、守卫、页面栈”“API 与数据层”三节。
2. 对照 [模块清单](frontend-modules.md) 看一遍 `admin-kit.js`、`report-kit.js`、`csv-transfer.js` 这 3 个最能代表页面组织方式的文件。
3. 打开 [维护指南](frontend-work-guide.md)，按里面命令启动浏览器模式/桌面模式，改一个只读页面验证流程。
4. 改功能前查 [路由权限总表](frontend-route-map.md)，再查 [维护指南的“改前/改后检查单”](frontend-work-guide.md#acceptance-checklist)。

## 快速运行

```powershell
# 仅前端静态预览（先启动一个可用的后端网关）
python -m http.server 19090 --bind 127.0.0.1 --directory frontend
# 浏览器打开 http://127.0.0.1:19090/，默认连接 http://127.0.0.1:8080

# 源码启动一体化桌面版（会启动网关与内嵌 WKGDB）
python -m desktop.main

# 独立后端 + 独立前端桌面壳
python -m desktop.backend_main --port 8080
python -m desktop.frontend_main --api-url http://127.0.0.1:8080

# 打包三个发布目录（onedir；耗时、会重建 build 下目录）
python -m scripts.build_desktop
```

浏览器模式的 `apiBaseUrl` 在 `frontend/js/config.js`；也可以用桌面独立前端的“服务状态 → 设置后端地址”。**不要把真实部署地址硬编码进页面代码。**

## 接手时必须知道的三件事

1. **前端没有自动化测试套件。** 仓库里没有 `package.json`、JS test runner 或 Playwright 配置；后端/HTTP 测试是 Python `unittest`。历史前端验证依赖开发机上的外部 Playwright 脚本与手工 GUI 走查。这不是理想状态，详见[测试现状](frontend-work-guide.md#testing)。
2. **桌面版必须在正常文件夹运行。** 如果 exe 位于带 Windows Low 完整性标签的 DSH 工作区（例如 `D:\database\...`），.NET 会把程序集当 Internet 来源而拒绝加载，表现是 `Failed to resolve Python.Runtime.Loader.Initialize ... Python.Runtime.dll`。请把发布 zip 解压到工作区外（例如 `D:\AcademicManagementSystem-v1.0.2`）。详细排查见根 [README](../../../README.md) 与 [维护指南](frontend-work-guide.md#low-integrity)。
3. **ZIP 批量导入已实现，但单个数据集模式仍保留。** CSV 页面包含“ZIP 批量导入”卡片：`app.api.csvUploadArchive()` 走 `POST /api/csv/import-archive`，支持任意子目录、导出文件/模板文件名识别、忽略非 CSV，并由后端按依赖顺序处理。每个文件的结果独立展示，**不是全局事务**；页面仍支持原有的逐数据集文件/粘贴导入。详见[架构文档 §14](frontend-architecture.md#csv-frontend)与[已知限制](frontend-work-guide.md#limits)。
4. **实体引用一律用搜索式下拉。** v1.1.1 起院系、专业、班级、课程、教学班、教师/人员、教室、学期、权限等引用字段使用 `components/searchable-select.js`（`searchable: true` 或工具栏的 `searchableSelectHtml`），不要退回原生 `<select>`、普通文本框或平铺多选框；表单/筛选都必须通过现有 `openFormDialog` / `createFilterBar` 路径。详见[维护指南 §6.5](frontend-work-guide.md#searchable-select)。

## 文档维护约定

- 新增/删除路由：同时改 `frontend/js/routes.js`、`frontend/js/page-loader.js`、`frontend/js/menu.js`（如需要菜单）、`frontend/js/pages/` 模块；然后更新 [路由权限总表](frontend-route-map.md) 和 [模块清单](frontend-modules.md)。
- 新增 core / component / 大页面：补 [模块清单](frontend-modules.md)；改公共 API 时同步 [架构文档](frontend-architecture.md)。
- 改变运行方式、构建方式、测试入口或绕过方案：补 [维护指南](frontend-work-guide.md)；如果影响用户操作，另补 `docs/` 下面向使用者的文档或 README。
- 权限码、路由守卫或 `menu.js` 发生变化时：[路由权限总表](frontend-route-map.md) 必须以 `routes.js` 为准重新核对；本表“授权”列是 **路由守卫**，后端接口可能还有更细的服务端授权。
