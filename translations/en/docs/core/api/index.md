> English translation of [docs/core/api/index.md](../../../../../docs/core/api/index.md). The Chinese original is authoritative.

# RetainPDF Backend API - Main Entry Point (Now located in docs/api)

**The only source of truth for external API usage is [docs/api/](../../api/README.md). Please refer to that document.** This page was previously the main entry point for the external API, but its content has been moved to `docs/api` as of November 24, 2026 (see [API documentation now located in docs/api](../../ops/planning/api-reorg/20261124-接口文档以docs-api为准.md)). The sections and numbering have been retained because they are still referenced in frontend code comments and operational documentation (e.g., "index.md 13.5", "index.md 1.1"). The links below point to the new locations, and no further content should be added here.

For internal design details (runtime, configuration, storage, event handling), see [docs/core/api/](README.md).

| Original Section | Current Location |
|---|---|
| 1. Basic Conventions (ports, authentication, envelopes, error codes) | [Response Format](../../api/00-约定/01-响应格式.md), [Authentication and Errors](../../api/00-约定/02-认证与错误.md) |
| 1. Health and Readiness | [Health Check, Ports, and CORS](../../api/00-约定/05-健康检查与跨域.md#健康和就绪) |
| 1.1 Origin and Host for Single Machine Mode | [Health Check, Ports, and CORS](../../api/00-约定/05-健康检查与跨域.md#单机模式的来源和主机) |
| 2. Recommended Frontend Access Points | [docs/api README](../../api/README.md) |
| 3. Library API (Shelves have been removed, delete tasks, document identity and document-level task history, metadata suggestions, translation versions) | [Books and Documents](../../api/13-书库/01-书与文档.md), [Metadata Suggestions](../../api/13-书库/03-元数据建议.md), [Delete Tasks](../../api/01-任务/05-删除任务.md) |
| 4. Upload API | [Create Task · Upload](../../api/01-任务/01-创建任务.md#上传) |
| 5. Create Task (including credentials, timeouts, stage recovery, proactive stage retries) | [Create Task](../../api/01-任务/01-创建任务.md), [Credentials](../../api/14-凭据/01-凭据.md), [Stage Actions](../../api/06-阶段操作/01-stage-actions.md), [Retry Stage](../../api/06-阶段操作/02-retry-stage.md), [Resume, Cancel, and OCR Ambiguity Handling](../../api/06-阶段操作/03-续跑取消与OCR歧义.md) |
| 6. Task Query and Events (including failure diagnosis, side-by-side viewing) | [Query Task Details](../../api/01-任务/02-查询任务详情.md), [Task List](../../api/01-任务/03-任务列表.md), [Event Overview](../../api/02-进度事件/01-事件总览.md), [Failure Structure](../../api/08-调试诊断/01-失败结构.md), [Side-by-Side Viewing](../../api/02-进度事件/04-实时译文.md) |
| 7. Output and Download | [Download Overview](../../api/07-产物下载/01-下载总览.md) |
| 7.5 Generic Data Extraction | [Generic Data Extraction](../../api/01-任务/06-通用取数.md) |
| 8. Auxiliary APIs for Side-by-Side Reading; Additional Resources for the Library (collections, tags, search, fonts, runtime resources) | [Reading API](../../api/12-阅读/01-阅读接口.md), [Collections, Tags, and Search](../../api/13-书库/02-合集标签与检索.md), [Fonts and Runtime Resources](../../api/13-书库/04-字体与运行资源.md) |
| 9. OCR-only API | [OCR-only Task](../../api/03-OCR/02-OCR-only任务.md) |
| 10. Terminology API | [Terminology](../../api/04-翻译/03-术语表.md) |
| 11. Provider Validation | [Provider Validation](../../api/08-调试诊断/05-服务商校验.md) |
| 12. AI Q&A, Chat, and Document Operations (Removed) | [docs/api README](../../api/README.md#ai-问答与-pdf-operation已删) |
| 13. Simple App Entry Point (Second Port) | [Health Check, Ports, and CORS · Ports](../../api/00-约定/05-健康检查与跨域.md#端口) |
| 13.4 Multi-User: What can website accounts access? | [Multi-User Mode](../../api/15-多用户/01-多用户.md#网站账号能访问什么) |
| 13.5 Multi-User: Page Quota | [Multi-User Mode · Page Quota](../../api/15-多用户/01-多用户.md#页数额度) |
| 13.6 Multi-User: Management Backend | [Multi-User Mode · Management Backend](../../api/15-多用户/01-多用户.md#管理后台) |
| 13.7 Multi-User: Platform Settings (Translation Models and OCR) | [Multi-User Mode · Platform Settings](../../api/15-多用户/01-多用户.md#平台设置翻译模型与-ocr) |
| 14. Storage and Ownership | [Storage Structure](storage.md) (internal) |
| 15. Topic Documentation | [docs/core/api/README](README.md) |