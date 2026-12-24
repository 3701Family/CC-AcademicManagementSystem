# 文档

## 接口文档

- [HTTP API 与传输协议](http-api.md)：独立 HTTP 网关的启动、路由、令牌、请求体和响应约定。
- [CSV 批量导入导出](csv-import-export.md)：15 个数据集、Python/HTTP 接口、列说明和导入顺序。
- [CSV 模板填写指南](csv-template-guide.md)：给填写者的 15 个 CSV 模板逐列说明、默认值、枚举、自然键、示例与常见报错。
- [Python Facade / HTTP API 参考](api-reference.md)：由当前代码公开 Facade 签名生成的完整接口索引。
- [WKGDB HTTP/JSON 通讯协议 v2](Communication-Protocol-v2.md)：后端访问 WKGDB 的数据库协议依据。

## 运行与部署

- [内嵌 WKGDB 运行说明](embedded-wkgdb.md)：内嵌发布包、自动启动/停止、数据目录、bootstrap admin 与冷备流程。

## 架构

- [学业管理系统后端架构](学业管理系统后端架构.txt)：项目分层、业务域、事务与运维设计。

## 开发交接

- [开发交接总览（后端 + 前端）](development/README.md)：先读这一页；包含后端与前端两套文档地图及各自阅读顺序。
- [前端交接总览](development/frontend-overview.md)：前端/桌面部分阅读顺序、目录、快速运行与交接注意事项。
- [前端架构与运行原理](development/frontend-architecture.md)：启动流程、路由/守卫/页面栈、API/缓存/幂等、事件、桌面桥接、样式与图表。
- [前端模块清单](development/frontend-modules.md)：入口、core、组件、图表与 62 个页面/工具模块的职责与 API。
- [路由与权限总表](development/frontend-route-map.md)：64 条路由的路径、组件与前端守卫条件。
- [前端维护与验收指南](development/frontend-work-guide.md)：运行方式、开发范例、测试现状、已知限制与验收检查单。

后端的架构、模块、数据规则、运行运维、测试验收与检查清单见总览页中“后端交接”部分（从 `development/architecture.md` 开始）。

## 项目说明

- [后端与 HTTP 网关说明](../README.md)
- [HTTP 网关模块说明](../academic_http/README.md)

## 来源

- `Communication-Protocol-v2.md` 复制自 WKGDB 发布包中的 HTTP/JSON 通讯协议 v2。
- `学业管理系统后端架构.txt` 复制自工作区根目录的架构文档。
- `api-reference.md` 由 `FacadeRouter.catalog()` 从当前代码自动生成。
- `http-api.md` 是 HTTP 网关详细说明的文档镜像，以 `academic_http/README.md` 为基础整理。
