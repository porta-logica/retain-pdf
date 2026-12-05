> English translation of [docs/core/api/index.md](../../../../../docs/core/api/index.md). The Chinese original is authoritative.

# RetainPDF Backend API - Main Entry Point (Now located in docs/api)

**The only source of truth for external API usage is [docs/api/](../../api/README.md). Please refer to that document.** This page was previously the main entry point for the external API, but its content has been moved to `docs/api` as of November 24, 2026 (see [API documentation now located in docs/api](../../ops/planning/api-reorg/20261124-use-docs-api-as-source-of-truth-for-interface-documentation.md)). The sections and numbering have been retained because they are still referenced in frontend code comments and operational documentation (e.g., "index.md 13.5", "index.md 1.1"). The links below point to the new locations, and no further content should be added here.

For internal design details (runtime, configuration, storage, event handling), see [docs/core/api/](README.md).

| Original Section | Current Location |
|---|---|
| 1. Basic Conventions (ports, authentication, envelopes, error codes) | [Response Format](../../api/00-Conventions/01-Response%20Format.md), [Authentication and Errors](../../api/00-Conventions/02-Authentication%20and%20Errors.md) |
| 1. Health and Readiness | [Health Check, Ports, and CORS](../../api/00-Conventions/05-Health%20Checks%20and%20CORS.md#健康和就绪) |
| 1.1 Origin and Host for Single Machine Mode | [Health Check, Ports, and CORS](../../api/00-Conventions/05-Health%20Checks%20and%20CORS.md#单机模式的来源和主机) |
| 2. Recommended Frontend Access Points | [docs/api README](../../api/README.md) |
| 3. Library API (Shelves have been removed, delete tasks, document identity and document-level task history, metadata suggestions, translation versions) | [Books and Documents](../../api/13-Library/01-Books%20and%20Documents.md), [Metadata Suggestions](../../api/13-Library/03-Metadata%20Suggestions.md), [Delete Tasks](../../api/01-Jobs/05-Delete%20a%20Job.md) |
| 4. Upload API | [Create Task · Upload](../../api/01-Jobs/01-Create%20a%20Job.md#上传) |
| 5. Create Task (including credentials, timeouts, stage recovery, proactive stage retries) | [Create Task](../../api/01-Jobs/01-Create%20a%20Job.md), [Credentials](../../api/14-Credentials/01-Credentials.md), [Stage Actions](../../api/06-Stage%20Operations/01-stage-actions.md), [Retry Stage](../../api/06-Stage%20Operations/02-retry-stage.md), [Resume, Cancel, and OCR Ambiguity Handling](../../api/06-Stage%20Operations/03-Resume,%20Cancel,%20and%20OCR%20Ambiguity.md) |
| 6. Task Query and Events (including failure diagnosis, side-by-side viewing) | [Query Task Details](../../api/01-Jobs/02-Get%20Job%20Details.md), [Task List](../../api/01-Jobs/03-Job%20List.md), [Event Overview](../../api/02-Progress%20Events/01-Event%20Overview.md), [Failure Structure](../../api/08-Debugging%20and%20Diagnostics/01-Failure%20Structure.md), [Side-by-Side Viewing](../../api/02-Progress%20Events/04-Live%20Translation.md) |
| 7. Output and Download | [Download Overview](../../api/07-Artifact%20Downloads/01-Download%20Overview.md) |
| 7.5 Generic Data Extraction | [Generic Data Extraction](../../api/01-Jobs/06-Generic%20Data%20Retrieval.md) |
| 8. Auxiliary APIs for Side-by-Side Reading; Additional Resources for the Library (collections, tags, search, fonts, runtime resources) | [Reading API](../../api/12-Reading/01-Reading%20API.md), [Collections, Tags, and Search](../../api/13-Library/02-Collections,%20Tags,%20and%20Search.md), [Fonts and Runtime Resources](../../api/13-Library/04-Fonts%20and%20Runtime%20Resources.md) |
| 9. OCR-only API | [OCR-only Task](../../api/03-OCR/02-OCR-Only%20Jobs.md) |
| 10. Terminology API | [Terminology](../../api/04-Translation/03-Glossaries.md) |
| 11. Provider Validation | [Provider Validation](../../api/08-Debugging%20and%20Diagnostics/05-Provider%20Validation.md) |
| 12. AI Q&A, Chat, and Document Operations (Removed) | [docs/api README](../../api/README.md#ai-问答与-pdf-operation已删) |
| 13. Simple App Entry Point (Second Port) | [Health Check, Ports, and CORS · Ports](../../api/00-Conventions/05-Health%20Checks%20and%20CORS.md#端口) |
| 13.4 Multi-User: What can website accounts access? | [Multi-User Mode](../../api/15-Multi-User/01-Multi-User.md#网站账号能访问什么) |
| 13.5 Multi-User: Page Quota | [Multi-User Mode · Page Quota](../../api/15-Multi-User/01-Multi-User.md#页数额度) |
| 13.6 Multi-User: Management Backend | [Multi-User Mode · Management Backend](../../api/15-Multi-User/01-Multi-User.md#管理后台) |
| 13.7 Multi-User: Platform Settings (Translation Models and OCR) | [Multi-User Mode · Platform Settings](../../api/15-Multi-User/01-Multi-User.md#平台设置翻译模型与-ocr) |
| 14. Storage and Ownership | [Storage Structure](storage.md) (internal) |
| 15. Topic Documentation | [docs/core/api/README](README.md) |