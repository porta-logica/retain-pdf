> English translation of [docs/ops/planning/frontend-migration/batch5/external-dissolution-map.md](../../../../../../../docs/ops/planning/frontend-migration/batch5/external-dissolution-map.md). The Chinese original is authoritative.

# `composition/external` Dissolution Mapping

This document outlines the execution basis for batch 5B, submission B8. It was created on 2026-09-08, based on the source code at that time.

**Prerequisites:** This mapping requires that tasks A1/A3/A4 of 5A are completed for the `@/platform/*` target paths ( `js/{config,contracts,utils,runtime,generated}` → `platform/`, `js/{mock,api}` → `platform/`, `js/app-framework` → `platform/store`).
**Reason:**  Before the migration is complete, files under `pages/` have no valid paths. This is known as the "gateway backlash."

**Scope:** 14 files / 16 imports in the features section; 17 files / 25 imports in the pages section.

## Three critical areas requiring manual review

### ① Implicit Side Effect: Reader AI Adapter Registration (Not detectable by type checking)

In `src/features/reader/domain/host/ai.ts` at lines 18 and 25, the following functions are called at the **module top level**: `setReaderAiConfigAdapters(...)` and `setAnswerEnhanceAdapters(...)`. The default implementation in `packages/reader/src/shared/ai/config.ts` is entirely empty:

```typescript
let _credentialsPort: CredentialsPort | null = null;
let _loadBrowserStoredConfig = () => null;
let _defaultModelBaseUrl = () => "";
```

This affects `hasModelApiKey`, `resolveReaderAiConfig`, `readSettingsModelApiKey`, and the `injectCitationMarkers` / `renderCitationFooter` functions that use `setAnswerEnhanceAdapters`. These **must** be imported via `@/features/reader/domain.js`. Directly linking to `@retainpdf/reader/runtime/ai` will bypass registration, causing the AI to always believe that the API key is not configured, and the type checker will incorrectly pass.

**Exceptions:** Constants and pure functions (e.g., `CREDENTIALS_CHANGED_EVENT`, `MISSING_MODEL_API_KEY_MESSAGE`, `sanitizeAssistantAnswer`) are safe to link directly to the package path.

### ② `as` Alias: `currentJobIdFor`

`external/features.ts` line 39 states: `export { currentJobId as currentJobIdFor }`.
The call site in `composition/create-runtime-features.ts` line 33 uses `currentJobIdFor`, but the actual name is `currentJobId`. The rewrite **must** be:

```typescript
import { currentJobId as currentJobIdFor } from "@/features/jobs/index.js";
```

Simply replacing the path will result in `undefined`. This is the only potential area where "batch 4 aliasing issues" could reappear.

The 8 functions with names ending in "Api" (e.g., `fetchGlossariesApi`) are renamed within `platform/api/index.ts`. The call site names remain the same, only the path is changed, which is safe.

### ③ Gateway Backlash: Determines Execution Order

The `FORBIDDEN_IMPORT_PATTERNS` array in `tests/architecture/architecture-boundaries.test.mjs` prohibits `/js/app-framework/store` within the scope of `src/pages`, `src/shared`, and `src/features`. The only exception is `isExternalGate()` (which includes `/composition/external`, files ending in `external.ts`, and `/src/features/*/domain/`).

| File | Transformation |
|---|---|
| `features/ingest/domain/{upload-store,workflow-view-store}.ts` | ✅ Legal (domain exemption) |
| `pages/home/state/{dialog,text,artifact-download-busy}-store.ts` | ❌ Gateway failure |
| `pages/home/composition/create-library-domain.ts` | ❌ Gateway failure |
| `pages/home/composition/types-split/common.ts` | ❌ Gateway failure |

Similarly, for the home features gateway at line 754: changing `MockModeBanner.tsx` to `@/js/config/runtime.js` will trigger the gateway, but changing it to `@/platform/config/runtime.js` will not.

⇒ **Task A4 (app-framework → platform/store) and task A1 (config → platform/config) must be completed before task B8.**

### One area excluded

The `isDesktopMode` function exists in two places: `js/state/desktop-state.ts` line 16 (with parameters) and `js/config/desktop-persistence.ts` line 19 (without parameters). The external conversion applies to the former. When an incorrect source is injected, the type checker **reports an error** (`TS2554: Expected 0 arguments, but got 1`), so it's not a silent issue and requires additional manual review.

## Summary of Target Locations

### `@/platform/config/api-constants.js`
`API_PREFIX` - 10 call sites

### `@/platform/config/runtime.js`
`apiBase`, `defaultModelApiKey`, `defaultModelBaseUrl`, `defaultModelName`, `defaultOcrProvider`, `defaultPaddleApiUrl`, `defaultPaddleToken`, `isMockMode`, `mockScenario`

### `@/platform/config/upload-constants.js`
`DEFAULT_FILE_LABEL`, `FRONT_MAX_BYTES`, `FRONT_MAX_PAGE_COUNT`

### `@/platform/config/persisted-config.js`
`loadBrowserStoredConfig`, `loadDeveloperStoredConfig`, `saveBrowserStoredConfig`, `savePersistedBrowserStoredConfig`, `savePersistedDeveloperStoredConfig`

### `@/platform/config/desktop-persistence.js`
`openDesktopOutputDirectory`, `savePersistedDesktopConfig`

### `@/platform/config/model-constants.js`
`DEFAULT_MODEL_VERSION` - ⚠️ Different source from the 18 `DEFAULT_*` entries in `workflow-config.ts`. They come from `workflow-defaults.js`.  The script will incorrectly modify this one.

### `@/platform/config/workflow-defaults.js`
`DEFAULT_BATCH_SIZE`, `DEFAULT_BODY_FONT_SIZE_FACTOR`, `DEFAULT_BODY_LEADING_FACTOR`, `DEFAULT_CLASSIFY_BATCH_SIZE`, `DEFAULT_COMPILE_WORKERS`, `DEFAULT_INNER_BBOX_DENSE_SHRINK_X`, `DEFAULT_INNER_BBOX_DENSE_SHRINK_Y`, `DEFAULT_INNER_BBOX_SHRINK_X`, `DEFAULT_INNER_BBOX_SHRINK_Y`, `DEFAULT_LANGUAGE`, `DEFAULT_MODE`, `DEFAULT_PDF_COMPRESS_DPI`, `DEFAULT_RENDER_MODE`, `DEFAULT_RULE_PROFILE`, `DEFAULT_TIMEOUT_SECONDS`, `DEFAULT_TRANSLATED_PDF_NAME`, `DEFAULT_TYPST_FONT_FAMILY`, `DEFAULT_WORKERS`

### `@/platform/contracts/app-contract.js`
`APP_EVENTS` - 5 call sites

### `@/platform/contracts/download-action-contract.js`
`PROTECTED_ARTIFACT_SELECTOR`

### `@/platform/store/store.js`
`createStore`, `type Store` - 7 call sites

### `@/platform/utils/{clipboard,error-diagnostics,downloads}.js`
`copyText` (2 call sites, each in `features.ts` and `shared.ts` - same-origin binding, will not break today, but both consuming modules need to be updated to the same new path), `messageForErrorBox`, `fileNameFromDisposition`, `prepareDownloadTarget`, `saveResponseDownload`

### `@/platform/api/index.js` (already exists)
`listCollections`, `fetchDocumentList`, `type DocumentRecord`, `fetchDocument`, 7 agent-operation functions, `askLibraryAi`, `AiAskError`, 6 conversation functions, `type ConversationRecord`, `validateDeepSeekToken`, `queryDeepSeekBalance`, `listCredentials`, `createCredential`, `updateCredential`, 7 `*GlossaryApi` functions, `submitUploadRequestHttp`

⚠️ These **must** go through the gateway and not directly to `@retainpdf/api/*`, otherwise the mock mode will silently use the real network.

### `@retainpdf/domain/job`
`buildJobWarningViewModel`, `normalizeJobPayload`, `summarizeStatus`, `isJobTerminal`, `isTerminalStatus`, `resolveSourcePdfDownloadName`, `resolveTranslatedPdfDownloadName`

### `@retainpdf/domain/job-status`
`adaptJobStageSnapshot` - ⚠️ The only entry from `job-status` in the entire table; all other entries in this batch are for `job`.

### `@retainpdf/reader/ai`
`AiMarkdownAnswer`, `type AiCitationLike`

### `@retainpdf/reader/runtime/ai`
`CREDENTIALS_CHANGED_EVENT` (constant, safe)

### `@/features/reader/domain.js` - See trap ①
`hasModelApiKey`, `resolveReaderAiConfig`, `sanitizeAssistantAnswer`

### `@/features/jobs/index.js`
`syncCurrentJobSnapshot`, `currentJobStoreFor`, `secondaryResourceStoreFor`, `mountJobRuntimeFeature`, `readActiveJobId`, `currentJobId as currentJobIdFor`

⚠️ `readActiveJobId` is for the **jobs** section, not the library section, so it's easy to misclassify.

### `@/features/library/index.js`
`createRecentJobsStatePort`, `createRecentJobActions`, `createRecentJobsRuntimePort`, `createRecentJobsReaderPort`, `createRecentJobsNavigationPort`, `createRecentJobsLibraryRefreshPort`, `createDocumentLibraryResource`, `mountRecentJobsFeature`, `createDocumentAutoNaming`

### `../../domain/dialog/failure-recovery.js` (relative path with the same function)
`queueFullTitle`, `retryCountdownSeconds` - Only used in `features/job-detail/ui/panels/FailurePanel.tsx`.

This is the only instance of a function that "goes around the main page gateway and comes back into the feature":
`job-detail/ui/panels/` → `pages/home/composition/external` → `features/job-detail/index.ts` → `features/job-detail/domain/dialog/failure-recovery.ts`.
It **must** be changed to a relative path, not to `@/features/job-detail/index.js`, because that would make the UI depend on its feature's barrel, creating a circular dependency.

### Side-effect imports
`pages/home/HomeApp.tsx:64` has `import "./composition/external/islands.js"` which becomes `import "@/features/library/ui/island/index.js";`

⚠️ This must be preserved and the relative order at the top of `HomeApp` must be maintained.  If removed, the `<library-search-island>` will become a lazy, empty tag, causing the search to silently fail. It won't report an error in jsdom, but it will be visible in a real browser.

### Direct deletion
- `composition/create-credentials.ts:23-24`, `create-workflow-upload.ts:31-32`: Empty imports
- `external/islands.ts:8`: `LIBRARY_SEARCH_ISLAND_TAG` - defined in place, zero consumers
- 8 external files themselves

## Pending: Two areas not covered by the mapping

| Current Path | Symbol | Description |
|---|---|---|
| `js/state/{developer,desktop}-state.ts` | 8 entries | To be determined by 5B's B10 (`platform/desktop/state.ts`) |
| `js/features/{home/state,app-shell/*}.ts` | 4 entries | To be split by 5B's B6/B7 |

Before B6/B7/B10 are finalized, these 12 entries will directly link to `@/js/...` (4 examples of this pattern already exist in `features/{ingest,library}`).

## Appendix: Dead imports that will disappear

Over 80 dead imports from `external` that are not used anywhere in the entire repository will disappear when the gateway is removed.  They are distributed as follows: `external/job.ts` (25), `external/features.ts` (45), `external/shared.ts` (8), `external/config.ts` (8), `external/state.ts` (2).