> English translation of [docs/ops/planning/api-reorg/20261124-接口文档以docs-api为准.md](../../../../../../docs/ops/planning/api-reorg/20261124-接口文档以docs-api为准.md). The Chinese original is authoritative.

# API Documentation: docs/api is the definitive source

2026-11-24. Branch: `docs/api-doc-entry`.

## Problem

There are three sets of API documentation, all claiming to be the entry point: `docs/api/` (Chinese Wiki, API directory generated from the API registration table), `docs/core/api/` (`index.md` states "External API main entry point"), and `backend/api/docs/api-spec/` (English specifications for each domain, with `backend/api/API_SPEC.md` as the index). The same information is often written in three different places, and when an interface is changed, it is often only updated in one place, leading to inconsistencies. For example, the top-level "stage" field for task details has long been deprecated, but it is still present in `docs/api/` and `index.md`. The `display_stage` field in events is written as `stage` in `index.md`. Information about credentials, metadata suggestions, and library usage is only available in `api-spec` and `index.md`.

## Decision

- **`docs/api/` is the authoritative source and the only external API documentation.** All fields, request/response formats, error codes, addresses, and how the frontend should interpret them should be documented here. When an interface behavior is changed, the corresponding section in `docs/api/` must also be updated.
- **`docs/core/api/` will only contain internal design documentation:** architecture, implementation details, configuration, storage, how events are stored, and reasons for the design choices. The README will clearly state: "See `docs/api/` for external API usage."
- **`backend/api/docs/api-spec/` will no longer contain content.** Only a README file pointing to `docs/api/` will be kept. `backend/api/API_SPEC.md` will be converted into a short guide. The files will be kept because `backend/api/scripts/check_architecture.py`'s `check_protocol_docs` function reads them.
- The sentence "When changing an interface, remember to update the relevant documentation" in `CLAUDE.md` will be updated to reflect that `docs/api/` is the authoritative source.

## Mapping (Original files, what they contained, to which category they belong, and where they will be moved)

### backend/api/docs/api-spec/ (14 files, all will be deleted, only the README will remain)

| Original File | Description | Moved to External Usage | Moved to Internal Design |
|---|---|---|---|
| `jobs.md` | Index and common conventions for job interfaces | Index, redundant, delete | — |
| `jobs-submission.md` | Upload, create job requests, credentials, OCR reuse, validation, anonymization, responses, execution order | `01-任务/01-创建任务.md` (upload, full request, limits, timeout, credentials, OCR reuse, response, execution order), `03-OCR/01-provider列表.md` (credential description, Paddle `transport`), `05-渲染/01-渲染参数.md` (defaults, limits) | `docs/core/api/runtime.md` "Handling uploads" |
| `jobs-query.md` | Projections and complete examples for lists and details | `01-任务/02-查询任务详情.md`, `03-任务列表.md`, `08-调试诊断/01-失败结构.md` | `docs/core/api/jobs-internals.md` |
| `jobs-retry-and-control.md` | Stage operations, retries, 409 reasons, local re-run, continuation, OCR ambiguity, cancellation | `06-阶段操作/01-stage-actions.md`, `02-retry-stage.md`, new section `03-续跑取消与OCR歧义.md`; 409 reasons: `00-约定/02-认证与错误.md` already exists | `jobs-internals.md` |
| `jobs-document-history.md` | Paged list of books, task history for books, translated version | New section `13-书库/01-书与文档.md` | `docs/core/api/library-internals.md` |
| `translation-diagnostics.md` | Translation entries, replaying, rewriting, revision history, four reports | `08-调试诊断/02-translation-debug.md` (rewriting), new section `06-翻译报告.md` | `jobs-internals.md` |
| `artifacts.md` | Reading area, files, artifact links, PDF, Markdown, packaging | `07-产物下载/01-下载总览.md` (comparison with PDF, packaging content, Range, reading long Markdown segments), new section `12-阅读/01-阅读接口.md` | `runtime.md` "Module boundaries" |
| `reader-read-model.md` | Interfaces used by the reading host, identity and coordinates, availability, real-time recovery | `12-阅读/01-阅读接口.md`, `02-进度事件/04-实时译文.md` | `runtime.md` "Port handover from the reading host" |
| `live-translation.md` | Layout for side-by-side translation, page snapshots, SSE, error codes, requirements from the content provider | New section `02-进度事件/04-实时译文.md` | `runtime.md` "Content provider requirements for side-by-side translation" |
| `credentials.md` | Credential interfaces, revision number, inline key import and cleanup, errors | New section `14-凭据/01-凭据.md` | `library-internals.md` "Credential repository" |
| `document-metadata.md` | Generation, listing, application, and errors for metadata suggestions | New section `13-书库/03-元数据建议.md`; Error table already exists in `02-认证与错误.md` | `library-internals.md` |
| `glossaries.md` | Glossary interfaces, CSV | `04-翻译/03-术语表.md` | — |
| `runtime-and-events.md` | Division of labor between Rust/Python, configuration and environment variables, envelopes, health checks, internal interfaces for model executors, metrics, status, events | New sections `00-约定/05-健康检查与跨域.md`, `02-进度事件/01-事件总览.md`, `02-display-stage与lane.md` | `runtime.md` (division of labor, stage contracts, module boundaries, configuration, model executor, metric counting) |
| `storage-and-errors.md` | Error envelopes, framework rejection table, storage layout, implementation notes | `00-约定/01-响应格式.md` ("Cannot parse the request itself") | `docs/core/api/storage.md` (table schemas, keys, backup directory), `runtime.md` (implementation of backup and recovery) |

### docs/core/api/

| File | Description | Action |
|---|---|---|
| `index.md` | Original "External API main entry point," 1229 lines | Content merged into various sections of `docs/api/` (Section 1 → `00-约定/05`, Sections 3 & 8 → `13-书库/`, `12-阅读/`, Sections 4 & 5 → `01-任务/01`, `14-凭据/`, `06-阶段操作/`, Section 6 → `01-任务/02`, `02-进度事件/`, Section 7 → `07-产物下载/01`, Section 7.5 → `01-任务/06-通用取数.md`, Section 10 → `04-翻译/03`, Section 11 → `08-调试诊断/05-服务商校验.md`, Sections 13.4-13.7 → `15-多用户/01-多用户.md`, Section 14 → `storage.md`). **The file will be kept:** Comments in three places in the `frontend/` codebase refer to sections in `index.md`, and the deployment package README refers to "1.1". It will be updated to a table showing which sections of the original `index.md` are now located in which sections of `docs/api/`. |
| `README.md` | Table of contents | Rewrite: The beginning will state that external API usage should be consulted in `docs/api/`, and a list of the internal design sections will be provided. |
| `backend.md`, `endpoints.md` | Compatibility redirects that simply say "merged into index.md" | Delete (not referenced in the repository) |
| `overview.md` | Service overview | Retain as an internal overview; the sections "Response packages" and "Frontend dependencies" are redundant and outdated (error envelopes do not have an "error" field). Replace with links to relevant sections in `docs/api/`. |
| `event-feed-v2.md` | Design of event feed v2 | Retain; Add a note at the beginning indicating that external parameters can be found in `事件总览`. External parts such as request parameters and 410 errors have already been merged into `02-进度事件/01-事件总览.md`. |
| `local-dev.md`, `storage.md`, `troubleshooting.md`, `query-acceptance.md` | Local development, storage, troubleshooting, acceptance records | These are all internal and will be retained. |
| New files: `runtime.md`, `jobs-internals.md`, `library-internals.md` |  | Will contain internal design information that was previously in `api-spec` and `index.md`. |

### New sections in `docs/api/`

`00-约定/05-健康检查与跨域.md`, `01-任务/06-通用取数.md`, `02-进度事件/04-实时译文.md`, `06-阶段操作/03-续跑取消与OCR歧义.md`,
`08-调试诊断/05-服务商校验.md`, `08-调试诊断/06-翻译报告.md`, `12-阅读/01-阅读接口.md`, `13-书库/01-04`, `14-凭据/01-凭据.md`,
`15-多用户/01-多用户.md`.

## Corrections based on code changes

- The top-level "stage" field for task details no longer includes `display_stage`/`stage`/`substage`/`lane`/`stage_detail`/`progress`/`background_stages` (testing prevents reverting), only `stage_snapshot` exists; the completion status is in `completion_note`; background stages are called `background_snapshots`.
- In events, `display_stage` only includes `ocr`/`translation`/`render`; if it cannot be determined, the key is not present; `done` does not appear anywhere; the `stage` field in events is an internal stage.
- The `event_type` in events only includes `progress`/`artifact`/`terminal`/`error`/`diagnostic`; `stage_transition` and `artifact_published` are `raw_event_type`; `lane` can also be `artifact` or `diagnostic`.
- The 409 reason for stage operations does not include `ambiguous_request`; the actual reason is `ambiguous_translation_request` or `ambiguous_ocr_dispatch`; the request body in the `actions` examples does not include `mode` or `create_new_job` (only fine-tuning requests do).
- In the library, collections (`/favorites`) have been deleted; tags returned with `tag_id` (reintroduced on 2026-11-21); the glossary list only returns summaries, not the terms; the candidate sources for metadata suggestions are 5.
- The editorial event `limit` error was changed to 400 on 2026-11-24; the `00-约定/04-限制.md` file incorrectly stated "within range," so it was also corrected.
- API keys are prioritized by the `RUST_API_KEYS` environment variable; if not set, they are read from `auth.local.json` (`runtime-and-events.md` was incorrect).

## Changed references

- Links: `docs/api/00-约定/02-认证与错误.md`, `01-任务/04-任务接口分类.md`, `docs/core/frontend/backend-changes-handoff.md` (three places linking to `api-spec`), `backend/api/README.md`, `backend/api/docs/README.md`, `backend/api/docs/LIBRARY_API.md`, `backend/api/OCR_Service_API.md`, `backend/api/frontend_request_example.md`, `backend/api/RENDER_OPTIONS_CONTRACT.md`, `contracts/README.md`, `docs/core/backend/ARCHITECTURE.md`, `docs/core/contributing/README.md`, `docs/core/contributing/ai-development.md`, `backend/packages/retainpdf-data/src/ocr_provider/TASK.md`.
- One line of code was changed in `backend/packages/retainpdf-api-base/src/error.rs`: the reference to `api-spec/document-metadata.md` was updated.
- The comments in three places in the `frontend/` codebase that refer to sections in `docs/core/api/index.md` were not changed (the frontend files are not managed by the backend), and old records in `docs/ops/planning/` and devlogs are not changed according to the rules; text in quotes, not links, were used to refer to the `api-spec`.
- Two files in `docs/core` that were related to external usage were also merged in the same branch (user: "Please complete the two unfinished items"):
  - The entire file `docs/core/rust_api/08-Provider 校验接口.md` was moved to `docs/api/08-调试诊断/05-服务商校验.md`, keeping the section number the same (the specifications for the contracts `provider-probes.v1` and `translation-providers.v1` mention "Section 3" and "Section 8," so the paths were updated, and the distribution was regenerated). The original file was kept only as a redirect.
  - The interface content in `docs/core/frontend/library-api.md` already exists in the `docs/api/13-书库/` section. It was changed to a page with frontend-specific notes (which `job_id` to use when reading, translation versions, fields to not display, deletion protection, deleted interfaces), with links to the details in `docs/api/`.
- In the glossary section, the sentence "Do not force replacement after translation" was corrected based on the code: string replacement is not performed; for ordinary translation engines, check if the user's terms have been used (using `glossary_term_missing`), and make corrections in the refinement stage; extracted terms are only included in the prompts.