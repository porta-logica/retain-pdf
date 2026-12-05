> English translation of [docs/ops/planning/error-codes/20261124-失败简报带失败码.md](../../../../../../docs/ops/planning/error-codes/20261124-失败简报带失败码.md). The Chinese original is authoritative.

# Failure Report with Failure Code, Region Not Supported Does Not Have a Separate Code (2026-11-24)

Branch: `feat/failure-brief-code`. The reason is that during the handover of `fix/llm-request-codes`, two tasks were left for the frontend:
- The "Model Unavailable" heading should be added to the failure card for book details.
- The editorial department needs to provide Chinese translations for the `model_unavailable` and `region_unsupported` reasons for stopping the process.

## Problem

- The failure card for book details reads the failure brief from the task list (`JobFailureBriefView`), which only contains the `category`. `upstream_model_unavailable` and `auth_failed` both fall under `auth`, so the card can only say "Credentials rejected" or "Go to settings to change the key." However, the user actually needs to change the model name.
- Even worse, when the region is not supported, the failure code is `auth_failed`, the card says "Go to change the key," but the `suggestion` says "Changing the API key will not work."
- The recovery hint (`recovery_hint`) also provides the "change the key" suggestion for `auth_failed`.

## Decision (User agreed on 2026-11-24)

1. Add an optional `failure_code` to the brief, taking the `failure_code` from the task failure. Only add, do not modify; if the failure code is missing when reading from the database, use the old `category` as a fallback and display "unknown." The brief should not contain this value (consistent with how `category` is obtained). Explicitly allow this key in the key set test.
2. For "Region Not Supported," do not create a separate code (`upstream_region_unsupported`). Keep the classification as `auth`, mark it as non-retryable, and continue the translation. Add a new entry to the recovery hint, suggesting that changing the network or service provider will not work. Modify the three paths (regular translation: `UpstreamRegionUnsupported`, Rust executor: `ExecutorRegionUnsupported`, agent: `AgentRegionUnsupported`). These remain subclasses of the "Key rejected" category, and the logic for stopping the entire translation remains the same. Do not modify existing records of failed tasks; they will still show `auth_failed`.
3. For the Rust fallback inference classification, `upstream_model_unavailable` and `upstream_region_unsupported` are also classified as `auth`, consistent with Python.
4. Providing the stop reason is a purely frontend task (the backend has already provided these values). The backend only needs to补 (complete) the missing value in `docs/api/02-进度事件/03-编辑部事件.md`.

Alternative (rejected): Allow the frontend to recognize OpenAI's original business code `unsupported_country_region_territory` – this only works for one provider, and will not recognize other providers.

## Frontend tasks to be done

See the top section of [Backend Changes Handover](../../../core/frontend/backend-changes-handoff.md): The failure card should first look up a table based on the `failure_code`. Add two new `STOP_REASON_TEXT` entries for the editorial department.