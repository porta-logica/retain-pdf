> English translation of [docs/ops/planning/frontend-migration/README.md](../../../../../../docs/ops/planning/frontend-migration/README.md). The Chinese original is authoritative.

# Frontend Migration Plan and Audit

This section outlines the risk assessments, accessibility audits, and phased implementation plans for the React migration.

- [Overall Risks and Migration Strategy](./risk-report.md)
- [Accessibility Audit of Legacy Code](./legacy-audit.md)
- [Blueprints for `recent-jobs` and `job-runtime`](./recent-jobs-blueprint.md)
- [Blueprint for Dialog Components](./dialogs-blueprint.md)
- [Blueprint for Reorganizing the Directory by Product Feature](./feature-layout-blueprint.md)
- 2026-10-31 [Basic Components and Metrics](./20261031-基础组件与刻度.md): Current state metrics; consolidate ten basic components into a single package under `packages/ui`; font sizes, rounded corner metrics; migrate in six steps based on functionality; implement rate limiting for custom controls and literal size dimensions.
- 2026-10-31 [Redesign of the Progress Page](./20261031-进度页改版.md): The "Progress" page for book details will be redesigned as a single card with four sections: a status bar (buttons only here, using primarily icons), a 2.5D progress bar, an error/editorial/details section, and an action row.
- 2026-10-31 [Integrating Usage into the Progress Page](./20261031-用量并进进度页.md): Remove the "Usage" tab; integrate usage data into the "Progress" page's status bar and a dedicated section; replace text with icons and numbers for the status bar, site time, and a checklist; hover to display the full text.
- 2026-10-31 [Progress Page HUD](./20261031-进度页HUD.md): Add a HUD (progress ring, time elapsed, model, token) below the status bar; display only one logo per stage in the progress bar; move all text to hover states and screen reader output.
- 2026-10-31 [Refining the Progress Page HUD](./20261031-进度页HUD收紧.md): Consolidate the HUD into a single line; replace the logo for each stage with its own icon, and add small labels below for usage, page count, model, and token.
- 2026-11-01 [Parallel OCR on the Progress Page](./20261101-进度页并行OCR.md): Display both stages simultaneously when OCR and translation are running in parallel; the OCR stage will link to the OCR sub-task, and the translation stage will link to the number of pages in `ocr_stream`.
- 2026-11-01 [Iconification of Interface Settings](./20261101-接口设置图标化.md): Replace OCR service providers, agent run modes, and confirmation actions with a row of icon cards; add small icons before field names.
- 2026-11-01 [Agent Compatibility Limited to OpenAI](./20261101-Agent只留OpenAI兼容.md): Remove the run mode selection and FX fields from the AI Agent card and ensure that it always defaults to OpenAI compatibility.
- 2026-11-01 [Removing Translation Override on the Progress Page](./20261101-进度页去掉翻译覆盖.md): Remove the translation override bar below the "Progress" page; task records remain in the "History" tab.
- 2026-11-01 [Removing the Chat Interface for Translation](./20261101-翻译去掉chat接口.md): Remove the `/chat/completions` endpoint from the translation interface; only keep OpenAI Responses and Anthropic; disable deep thinking by default.
- 2026-11-01 [Moving Notes to the Studio](./20261101-放在笔记里.md): When using `?embed=studio`, handshake with the Notes Studio, dynamically adjust brightness, and add a jump link; add a "Save to Notes" option on hover for reading pages; do not soft-open the reading layer when embedding.
- 2026-11-02 [Notes Button on the Reading Page](./20261102-阅读页笔记按钮.md): When in Notes Studio, add a "Notes" button to the top bar of the reading page to open and close the book's notes within the Studio.
- 2026-11-02 [Informing the Studio of the Reading Position](./20261102-告诉Studio读到哪.md): When in Notes Studio, send the `reading` value (book and page) when turning pages on the reading page, allowing the Studio's AI to respond with "this page."
- 2026-11-02 [Delegating "AI" on the Reading Page to the Studio](./20261102-阅读页AI交给Studio.md): When the Studio recognizes `ask-ai`, open the Studio's AI from the "AI" button on the reading page instead of opening the internal terminal.
- 2026-11-02 [Local Page Turning for the Same Book](./20261102-同一本书原地翻页.md): When the Studio opens a different section of the book currently being read, turn the page locally without reloading the PDF.
- 2026-11-03 [Addressing the Most Painful Issues on the Reading Page](./20261103-阅读页先修最烦的几处.md): Add text to the mode tabs; prevent vertical bars and the bottom bar from obscuring the book content; move the directory and search functionality to the left sidebar, implemented as blocks.
- 2026-11-03 [Fast Loading for Large Books](./20261103-大书打开要快.md): Display the page without waiting for all block data (regions); download the PDF before displaying the page; reduced loading time from 3.3 to 0.5 seconds for a 726-page book.
- 2026-11-03 [RetainPDF Should Not Use its Own AI](./20261103-RetainPDF不要自己的AI.md): Remove the agent terminal and canvas from the reading page, remove the "AI Q&A" on the homepage, and remove the configured AI Agent; only use the Studio's AI.
- 2026-11-03 [GLM-OCR Should Not Limit Page Count](./20261103-GLM不限页数.md): The maximum number of uploaded pages should match the OCR selection in the settings (999 for PaddleOCR, 600 for MinerU, unlimited for GLM-OCR).
- 2026-11-12 [Feature Registry](./20261112-功能登记表.md): Do not implement a complete plugin system; organize settings into columns; move book details, the homepage tab, and the homepage popup to individual entries in their respective directories; draw the homepage based on a table; first implement the settings columns; then add feature dependency checks and a "New Feature Checklist."
- 2026-11-12 [Reading Page Improvements](./20261112-阅读页改进.md): Three phases of improvements based on the initial assessment: first, fix search, hover box numbering, retries, and legacy issues; then, implement zoom, directory, eye protection, citation preview, and paragraph positioning; finally, add cross-device progress, a Markdown panel, and performance improvements for large books.
- 2026-11-26 [MinerU In-Line Formula Hover and Markdown Rendering Issues](./20261126-MinerU行间公式悬停与渲染.md) (pending Windows packaging verification)

These files describe the migration process and are not the sole source of truth for the current frontend architecture. The main entry point is:
[Frontend Main Document](../../../core/frontend/README.md).