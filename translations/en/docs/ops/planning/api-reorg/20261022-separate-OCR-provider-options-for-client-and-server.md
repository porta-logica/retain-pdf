> English translation of [docs/ops/planning/api-reorg/20261022-OCR提供方选项分客户端和服务器.md](../../../../../../docs/ops/planning/api-reorg/20261022-OCR提供方选项分客户端和服务器.md). The Chinese original is authoritative.

# OCR Provider Options: Client-Side vs. Server-Side

> Date: 2026-10-22
> Branch: `fix/ocr-server-owned-options`
> Source: [Settings and Platform Interface Audit](20261022-settings-and-platform-interface-audit.md) Section 1, Section 3, item 5;
> Details: [A. Service Providers, Keys, and Usage](20261022-settings-and-platform-interface-audit-details/A-provider-keys-and-usage.md) Items 2 and 12.

## Problem

When creating a task, the `ocr.options` in the request are placed on top of the default values in `ocr_providers.json` (in `worker_command/stage_specs.rs`'s `provider_options_for_stage`) and written into `provider.spec.json`. The pipeline (`provider_pipeline._args_from_spec`) passes the `options.command` to `local_command_driver`, which uses `shlex.split` followed by `subprocess.run` with the entire environment of the backend process. This means that in single-machine mode, you can call `POST /api/v1/jobs` with something like `{"ocr": {"provider": "local", "options": {"command": "<any command>"}}}` to make the server run any command. The `raw_provider` (which determines which converter receives the raw result) can also be modified in the request. The `GET /providers/ocr` endpoint lists `command` as an option and provides default values configured by the operations team, making it appear as if the client is supposed to fill it in. In multi-user platform mode, the `ocr.options` are cleared (`lifecycle/launcher.rs`), but this doesn't happen in single-machine mode.

Before making the changes, three tests were written to demonstrate the current behavior (all of these tests were failing before the changes):

- `retainpdf-data` `stage_specs::tests::provider_stage_options_never_take_server_owned_options_from_the_request`: The `command` and `raw_provider` from the request are directly present in the stage spec's options.
- `retainpdf-api` `api_tests::jobs_creation::every_entry_rejects_server_owned_ocr_options`: A `POST /jobs` request with `ocr.options.command` successfully creates a task and puts it in the queue.
- `backend/pipeline` `test_local_command_server_owned.py`: The `options.command` in the stage spec is executed (a marker file is written).

## Rules

Options are divided into two categories:

- **Client-Fillable:** These options can be included in the task creation request within the `ocr.options` section, overriding the configuration defaults (as before).
- **Server-Defined Only:** These options only come from `ocr_providers.json` and environment variables. If included in the request, the request will return a 400 error. The stage spec will only contain the server's values, and the pipeline will not recognize the values in the stage spec.

To determine which category an option belongs to (using the same logic across Rust in `retainpdf-data` `ocr_provider::catalog::option_is_client_settable` / `is_server_owned_ocr_option`, Python in `ocr_provider_config.is_server_owned_ocr_option`):

1. `command` and `raw_provider` are always server-defined only, regardless of the provider or configuration (defined in `SERVER_OWNED_OCR_OPTION_KEYS`).
2. If the configuration specifies `"client_settable": true/false`, it should be followed (this is only intended to be used to allow client-fillable options other than the ones listed in rule #1).
3. Options that include `env` are server-defined only - this indicates that the value is set using an environment variable configured by the operations team.
4. All other options are client-fillable. Options not registered in the configuration (e.g., Paddle CLI's `cli_timeout`, `use_*` switches) also fall into this category.

Rule #2 is a provision for future command-based providers: if you want to allow clients to specify values for things like timeouts that have an `env` setting, you can explicitly specify `client_settable: true` in the configuration.

## Classification of Each Option

This table lists all the options in `backend/config/ocr_providers.json` (and the equivalent definition in `retainpdf-core` `provider_config.rs` and Python's `ocr_provider_config.py` if the file is not present). The `retainpdf-data` `catalog::tests::every_configured_option_is_classified` test ensures that this table is up-to-date: it will fail if you add an option to the configuration without classifying it.

| Provider | Option | `env` Present | Category | Reason |
|---|---|---|---|---|
| mineru | `model_version` | No | Client-Fillable | Selects the MinerU model (e.g., `vlm`); the frontend consistently sends this in the top-level field with the same name. |
| mineru | `language` | No | Client-Fillable | Specifies the language for recognition. |
| mineru | `disable_formula` | No | Client-Fillable | Enables/disables formula recognition. |
| mineru | `disable_table` | No | Client-Fillable | Enables/disables table recognition. |
| paddle | `transport` | No | Client-Fillable | Specifies the transport method (`official_http` / `official_cli`); the allowed values are validated during task creation. The program executed by `official_cli` comes from the server's `RETAIN_PADDLE_CLI_PATH` or the `PATH` variable (and not from the request). |
| paddle | `paddle_model` | No | Client-Fillable | Selects the Paddle model; there is a table of aliases. |
| paddle | `paddle_api_url` | No | Client-Fillable | The frontend consistently sends this in the top-level field (in `buildOcrPayload`); the `options` field is not actually read by the pipeline (it reads the top-level `ocr.paddle_api_url`). The key will be sent to the address specified in the request (see "Not Done" section). |
| local | `command` | Yes (`RETAIN_LOCAL_OCR_COMMAND`) | Server-Defined Only | Used by the pipeline for execution. |
| local | `raw_provider` | Yes (`RETAIN_OCR_RAW_PROVIDER`) | Server-Defined Only | The converter name configured by the operations team, matching the format of the command output. |

The `ocr.options` key is also read by the pipeline and is client-fillable: Paddle CLI's `cli_model_type`, `cli_request_timeout`, `cli_poll_timeout`, `cli_timeout` (with a maximum of `PADDLE_CLI_MAX_TIMEOUT_SECONDS`), and several switches and thresholds (e.g., `use_doc_orientation_classify`) that are formatted as fixed parameters like `paddleocr api --<name> <value>` (where the value is a separate argument and is not passed through the shell). Client credentials like `credential`, `token`, and `api_key` for command-based providers are also included (imported into the credential library when creating the task, but not included in the stage spec).

## Where to Enforce

- **Task Creation:** The `validate_client_ocr_options` function in `retainpdf-jobs` `lifecycle/validation.rs`, similar to `validate_runtime_limits`, is called at the beginning of the two `build_job_snapshot` functions (`build_translation_job_snapshot` and `build_ocr_job_snapshot`) for all `submit_job` calls: `POST /jobs`, the book's `/translate` and `/ocr` endpoints, retries, and stage retries. It returns a 400 error with the message " `ocr.options.command is server-owned; configure it on the server (backend/config/ocr_providers.json or the option's environment variable), not in the request`" when encountering server-defined options, listing all the problematic keys. If no `reason` is provided, it indicates a client-side error. In multi-user platform mode, this validation is performed before clearing the `ocr.options`, so this code is not reached.
- **Retry Overrides:** The two merge functions in `actions/stage_retry_overrides.rs` also call this validation after merging the `ocr` section. This is how in-place rendering and editing are validated.
- **Double-Check:** The `provider_options_for_stage` function skips client-defined options and only provides the default values from the configuration.
- **Python Fallback:** The `provider_pipeline._args_from_spec` function uses `client_ocr_options` to remove server-defined options from the stage spec, preventing `local_ocr_command` and `local_orig_provider` from being populated from the spec. The `local` provider behaves the same way as other configured command providers: the command comes from the default value in `ocr_providers.json` (read each time) and from environment variables. The `local_command_driver` no longer recognizes the `args.command` and `args.raw_provider` attributes. Even if there's a bug in Rust, the command from the request won't reach `subprocess.run`.

## Handling Existing Tasks

Prior to 2026-10-22, tasks created without this validation might have `command` and `raw_provider` values stored in `request_payload.ocr.options`. Retries and stage retries copy the request of the original task and then run `submit_job` again, which would prevent these older tasks from being retried if the validation were applied immediately.

The chosen approach is to **remove these values during the copy process**, rather than validating them before the copy:

- `actions/rerun.rs`'s `build_rerun_request` and `actions/stage_retry_request.rs`'s `build_retry_request` (also used by OCR ambiguity resolution) call `strip_server_owned_ocr_options` after copying the request.
- `prepare_in_place_render_job` also removes these values.
- Because these values are removed after the copy, if they are included in the overrides, a 400 error will be returned, rather than being silently ignored.
- The `submit_job` validation does not consider the source of the request, so this applies to all entry points. If we were to skip the validation before the copy, we would need to add a "skip validation" switch to `NewJob`, which would create a new security vulnerability.

Removing these values does not affect the operation of existing tasks: these values should be defined by the server anyway, and removing them will simply use the configuration and environment variables. For tasks that derive a `{id}-ocr` subtask, the original task's request is copied without going through `submit_job`, so if these values are still present in the original request, the double-check and Python fallback will prevent them from being used. Snapshots in `submissions.txt` now include cases where an original task with `command` in its OCR retry, translation retry, or re-run (in-place rendering) succeeds, and the new request contains `{}` for `options`.

## `GET /providers/ocr`

Both scenarios are implemented: each option includes `client_settable` (added), and server-defined options still list their `default` value as `null`.

- Adding only `client_settable` without hiding the default value: operations staff can see the command that is configured on the server, which often includes the local path, for all logged-in users (see detail #12).
- Hiding the default value completely: the client will not know that the provider requires a server-configured command, and the options for `local` will appear as an empty table. The `env` names are also important for operations to troubleshoot.

Therefore, list the options, indicate whether they are client-fillable, and provide a `null` value. The set of keys has not changed; the `default` value was already potentially `null` (if not specified in the configuration). The actual default values used by the pipeline are obtained from `provider_public_definitions`, while the API uses the new `provider_client_definitions`. The `env` names and `artifact_layout` are also included (as mentioned in detail #12, but not part of this change).

The contract `contracts/ocr-providers.v1.schema.json` (`@retainpdf/contracts/ocr-providers`) now reflects these changes. The process outlined in `contracts/README.md` is followed to generate the TypeScript definitions, register the exports, run linting, generate code, and run package-boundary tests. The Rust test `api_tests::providers::list_ocr_providers_matches_published_schema` compares the actual API response against the published schema, checking that only `env` is allowed to be absent, and that the `default` value is `null` for options with `client_settable: false`.

## Client-Side Verification

The frontend (including `frontend/desktop` and `frontend/web/scripts`), `backend/ai`, `backend/cli`, and `ops` have been checked using `git grep`:

- Frontend: The `buildOcrPayload` function in `features/ingest/domain/workflow/payload.ts` sends `provider`, `credential_ref` or `<provider>_token`, `model_version`, `language`, and `page_ranges`. For Paddle, it includes the top-level `paddle_api_url`. **It does not send `ocr.options`**. The book's `assembleOcrPayload` / `assembleTranslatePayload` also stack page numbers on top of this, but do not include any `ocr.options`. The `overrides` for retries only include `translation` (for the book's re-translation) and `render.engine` (`use-book-detail-stage-actions.ts`), but not `ocr`. The frontend does not call `GET /providers/ocr` (it uses a hardcoded `platform/config/providers.ts`). This change does not affect the frontend.
- `frontend/web/scripts/frontend-status-smoke.mjs`: The `--ocr-options <json>` flag is passed directly into `ocr.options`, and the help text mentions `local requires a configured command`. Passing `{"command": …}` to run local OCR will result in a 400 error. The `transport` option for Paddle is not affected. This needs to be documented, and the frontend help text needs to be updated (the backend will not change the frontend code).
- `backend/ai`: The `options` in `agent_command_broker.py` and `runtimes/fx_acp.py` are agent-specific parameters, not part of the task creation request. There are no places where `ocr.options` is sent during task creation.
- `backend/cli`: The `ocr_options` in `cmd/setup.rs` is a menu for selecting OCR providers, and does not send `ocr.options`.
- Desktop: The `RETAIN_OCR_PROVIDER_CONFIG` in `frontend/desktop/src/main/backend-env.js` only points to `backend/config/ocr_providers.json` (Rust and Python read the same file) and does not include `RETAIN_LOCAL_OCR_COMMAND`, so tasks are not created.

## Not Done

- **`ocr.paddle_api_url` and `translation.base_url` will send the server's configured key to the request's specified address** (mentioned in detail #2): The validation for `validate_provider_base_url` has not been implemented. This is a separate issue (key exposure, not command execution) and needs to be addressed with the frontend team before tightening the rules. This will not be addressed in this change.
- `GET /providers/ocr` still includes the `env` names and `artifact_layout`.
- Task details (`request_payload.ocr.options`) will still display the `command` that was previously stored for older tasks (even though it is just client-provided data and not a key), but this value will not be present in new tasks created after the change.

## Documentation

- `docs/api/03-OCR/01-provider列表.md`, `04-local-command插件.md` (remove "task request or stage spec" from the reading order), `05-remote-command插件.md`
- `docs/api/01-任务/01-创建任务.md`, `docs/core/api/index.md`, `backend/api/docs/api-spec/jobs-submission.md`
- `docs/api/00-约定/02-认证与错误.md` (add a section at the end), `03-分页.md` (`/providers/ocr` is not paginated)
- `backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/README.md`
- `contracts/README.md`, `backend/contracts/README.md`
- Handover document: `docs/core/frontend/backend-changes-handoff.md` (add to the end)