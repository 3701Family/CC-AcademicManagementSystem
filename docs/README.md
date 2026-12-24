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

- [后端开发交接手册](development/README.md)：面向接手人的总览和阅读顺序，覆盖架构、模块、数据规则、运行运维、测试验收与交接检查清单。

## 项目说明

- [后端与 HTTP 网关说明](../README.md)
- [HTTP 网关模块说明](../academic_http/README.md)

## 来源

- `Communication-Protocol-v2.md` 复制自 WKGDB 发布包中的 HTTP/JSON 通讯协议 v2。
- `学业管理系统后端架构.txt` 复制自工作区根目录的架构文档。
- `api-reference.md` 由 `FacadeRouter.catalog()` 从当前代码自动生成。
- `http-api.md` 是 HTTP 网关详细说明的文档镜像，以 `academic_http/README.md` 为基础整理。
