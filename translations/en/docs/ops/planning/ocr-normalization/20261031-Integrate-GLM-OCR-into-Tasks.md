> English translation of [docs/ops/planning/ocr-normalization/20261031-GLM-OCR接进任务.md](../../../../../../docs/ops/planning/ocr-normalization/20261031-GLM-OCR接进任务.md). The Chinese original is authoritative.

# Integrating GLM-OCR

2026-10-31, Step 3 of integrating GLM-OCR (previous steps: [Adapter](20261031-GLM-OCR-Adapter.md), [Calling Layer](20261031-GLM-OCR-Call-Layer.md)).

## Decisions

- **Use a configuration-based command provider, without adding a Rust enum:** Add `glm_ocr` to `backend/config/ocr_providers.json` with `kind: remote_command`.
  The existing Rust logic: `is_configured_command_provider` is true → handles locally, passes to the Python provider worker (`uses_provider_worker`), performs task validation, credential import (`ocr.options.credential` → managed credentials), and credential referencing from the stage spec (`env:RETAIN_GLM_OCR_API_TOKEN`).
  Adding `OcrProviderKind::GlmOcr` would require modifying around fifteen `match` statements (as researched), and wouldn't provide any benefit. Also, add the default definitions for "no configuration file" in both Rust and Python.
- **Use a single ZhiPu key:** (User: "Only use one API key, because glm5.3-flash can also be used together"). GLM-OCR itself doesn't have a key (no credentials, requests, or server environment variables). When the translated `base_url` host is `open.bigmodel.cn`, the translated key (`shared_zhipu_translation_key` in `retainpdf-runner` `worker_process.rs`) is used for credential injection by the worker.  Translation keys from other providers are not passed to ZhiPu; borrowed keys are added to the de-identification list.
- **Pure OCR tasks cannot borrow credentials:** When creating a task, `clear_translation_secret_sources` clears the translation credentials. Modifying the task creation credential handling is not feasible this time; therefore, the documentation will explicitly state that pure OCR tasks require a dedicated key.
- The list order is: mineru, paddle, glm_ocr, local. The functionality will remain command-based (only accepts uploaded local files).

## Frontend Changes (to be passed to the frontend team)

| File | Current State | Change To |
|---|---|---|
| `frontend/web/src/platform/config/providers.ts` | `OCR_PROVIDER_DEFINITIONS` hardcoded with paddle and mineru | Add `glm_ocr` (display name: GLM-OCR), or change to read from `GET /api/v1/providers/ocr` |
| OCR Credentials for Task Creation (`app/home/composition/create-credentials.ts`, `features/ingest/domain/workflow/payload.ts`, `features/credentials/domain/save-flow.ts`) | Special cases for `paddle_token` and `mineru_token` | For `glm_ocr`, the key should be provided through `ocr.credential_ref` (`ocr_provider_token`, provider `glm_ocr`) or `ocr.options.credential`.  The user can leave it blank if ZhiPu translation is selected (backend uses the translated key).  Add a note on the UI. |
| `frontend/desktop/app/backend/config/ocr_providers.json` | Desktop version has a copy of the configuration | Synchronize with the new `glm_ocr` entry added in `backend/config/ocr_providers.json` |
| Source Selection | — | When `glm_ocr` is selected, do not provide a URL source (`supports_remote_url_submit=false`) |

## Not Implemented

- The command-line `retainpdf` OCR provider list (`retainpdf-config` `OCR_PROVIDERS`) only includes paddle and mineru. Integrating GLM requires changes to how tasks are constructed, which will be addressed separately.
- The multi-user platform settings (`PLATFORM_OCR_PROVIDERS`) will not be modified: multi-user support has been discontinued (2026-10-16).

## Verification

- Rust use case: Borrow ZhiPu translation key (`RETAIN_OCR_CREDENTIAL` and `RETAIN_GLM_OCR_API_TOKEN` are the same, and are added to the de-identification list). Do not borrow keys from other providers, prioritize the user's own key, and do not borrow from other command-based providers. `glm_ocr` is a `remote_command`, only accepts local files, and uses `RETAIN_GLM_OCR_API_TOKEN` for credentials.
- Add `glm_ocr` to the provider listing use case (catalog, `GET /providers/ocr`). Update the contract specifications and regenerate DTOs.
- End-to-end testing of the development stack (task creation → OCR → translation): See merge request description.