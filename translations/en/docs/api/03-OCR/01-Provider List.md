> English translation of [docs/api/03-OCR/01-provider列表.md](../../../../../docs/api/03-OCR/01-provider列表.md). The Chinese original is authoritative.

# OCR Provider List

## API

```http
GET /api/v1/providers/ocr
```

This endpoint retrieves information about the OCR providers currently supported by the backend, including their credentials, configurable options, capabilities, and output formats.
The response is paginated, but only a few providers are typically listed. The structure of the response is defined by the contract `contracts/ocr-providers.v1.schema.json` (located at `@retainpdf/contracts/ocr-providers`, last updated 2026-10-22).

## Response Example

```json
{
  "code": 0,
  "message": "ok",
  "data": [
    {
      "key": "paddle",
      "display_name": "PaddleOCR",
      "provider_kind": "remote",
      "credential": {
        "field": "paddle_token",
        "env": "RETAIN_PADDLE_API_TOKEN",
        "required_for": ["remote_url", "local_upload"]
      },
      "options": {
        "paddle_model": {
          "type": "string",
          "default": "PaddleOCR-VL-1.6",
          "aliases": {
            "paddleocr-vl": "PaddleOCR-VL-1.6"
          },
          "choices": [],
          "required": false,
          "client_settable": true
        }
      },
      "capabilities": {
        "supports_remote_url_submit": true,
        "supports_local_file_upload": true,
        "supports_polling": true,
        "supports_download_bundle": true,
        "supports_extra_formats": false,
        "supports_formula_toggle": false,
        "supports_table_toggle": false
      },
      "artifact_layout": {
        "provider_result_json": "paddle_result.json",
        "provider_bundle_zip": "paddle_bundle.zip",
        "provider_raw_dir": "paddle_raw",
        "layout_json": "paddle_result.json"
      }
    }
  ]
}
```

The following options are only configurable on the server and are listed without default values:

```json
"options": {
  "command": {
    "type": "string",
    "default": null,
    "env": "RETAIN_LOCAL_OCR_COMMAND",
    "aliases": {},
    "choices": [],
    "required": false,
    "client_settable": false
  },
  "raw_provider": {
    "type": "string",
    "default": null,
    "env": "RETAIN_OCR_RAW_PROVIDER",
    "aliases": {},
    "choices": [],
    "required": false,
    "client_settable": false
  }
}
```

## Options: Client-Configurable vs. Server-Defined (2026-10-22)

The `options.<key>.client_settable` field (added recently) indicates whether a specific option can be included in the `ocr.options` section of a job creation request:

- `true`: Client-configurable. Examples include `transport` and `paddle_model` for Paddle, and `language` for MinerU.
- `false`: Server-defined only. This includes options like `command` (for local or command-line OCR execution), `raw_provider` (specifying the converter for raw results), and options that have an `env` setting but lack `client_settable: true`. The `default` value for these options is always `null`. These values are determined by the server's configuration and environment variables. Attempting to include these options in a job creation request will result in a 400 error: `ocr.options.command is server-owned; configure it on the server …`.
- Any options not listed here (e.g., `cli_timeout` for Paddle CLI) that are not `command` or `raw_provider` are considered client-configurable.

The reasoning behind the categorization of each option is explained in [OCR Provider Option Categorization: Client vs. Server](../../ops/planning/api-reorg/20261022-separate-OCR-provider-options-for-client-and-server.md).

## Provider List: The Single Source of Truth (2026-11-12)

The list of supported providers is maintained in a single location: `backend/config/ocr_providers.json`. The `rust_api` compiles this file into the application (and cannot be read at runtime if the file is missing), and the Python pipeline reads the same file (with an error if it's not found, and no manual backups). The `retainpdf setup` command also uses this file to populate the OCR options (for providers that require a token, where the token key is `ocr.<provider_name>_token`). Each provider has a `rank` value, which determines the order in which they are listed in this API and the command-line interface. The design for this system is described in [Backend Plugin Architecture](../../ops/planning/plugin-architecture/20261112-Backend-Pluginization-Overall-Plan.md).

## Capabilities and Limitations (2026-11-12 onwards)

The capabilities of each provider are also defined in the list and are returned as-is by this API (the code uses these values directly, rather than relying on the provider name).

| Field | Meaning | How it's written in the list |
|---|---|---|
| `docs_url` | URL to the provider's documentation or a page to obtain an API key. If not applicable, set to `null`. | `"docs_url": "https://…" ` |
| `limits.max_pages` / `limits.max_file_bytes` | Maximum number of pages allowed for a job submission, including environment variable overrides. `0` means unlimited. Exceeding these limits will result in a 400 error during job creation. | `"limits": {"max_pages": {"default": 600, "env": "RUST_API_MINERU_MAX_PAGES"}, "max_file_bytes": {"default": …, "env": …, "inclusive": false}}`; `inclusive: false` means the limit is exclusive (must be less than the maximum). |
| `streams_pages` | Indicates whether completed pages are streamed incrementally (for tasks involving translation after OCR): `always` / `never` / `chunked_upload` (only when submitting the entire file using the official HTTP API). | `"streams_pages": "always"` |
| `shares_translation_key_host` | Indicates whether the provider can borrow a translation host key if it doesn't have its own (only if the translation service is hosted on that provider). If not possible, set to `null`. | `credential.shared_with_translation_host` |

`limits.chunked_upload_exempt`: If `true`, the `max_file_bytes` limit is not applied to entire translation tasks (OCR followed by translation) when uploaded in chunks. This setting is defined in `max_file_bytes.chunked_upload_exempt` within the provider's configuration.

Current values: MinerU (600 pages, < 200MB, `never`); PaddleOCR (999 pages, <= 100MB, `chunked_upload`, with file size ignored for entire translation tasks (2026-11-12 onwards); pure OCR tasks, or tasks using `paddle_api_url` and `transport=official_cli`, still submit the entire file with a 100MB limit); GLM-OCR (unlimited, `always`, borrows a key from `open.bigmodel.cn`); Local OCR (unlimited, `never`).

## `provider_kind`

- `remote`: A remote provider built into the backend, such as MinerU and Paddle.
- `local_command`: A local command-line provider configured on the server.
- `remote_command`: A remote command-line provider configured on the server.

GLM-OCR (智谱 GLM-OCR, added 2026-10-31) is also a `remote_command` provider and runs within the Python provider worker. See [GLM-OCR](./06-GLM-OCR.md) for usage and key sourcing.

## Parallel Processing (2026-10-31 onwards)

For entire tasks (`book`, `translate`), if the OCR process can stream completed pages incrementally, the OCR sub-task and the translation stage run concurrently, with the translation following the OCR process one round at a time (event format is described in [GLM-OCR](./06-GLM-OCR.md#和翻译并行2026-10-31)).

- `glm_ocr`: Submits 10 pages at a time serially (智谱 queues based on key, concurrency does not improve speed). The OCR sub-task's `substage` is `glm_ocr`.
- `paddle` (2026-11-01): For official cloud services (when `paddle_api_url` is not specified), the official HTTP API, and file uploads, the input file is split into chunks of 10 pages and submitted in parallel (up to 4 chunks). This significantly reduces processing time (e.g., a 34-page document that previously took 46-94 seconds now takes 11-24 seconds). Once a chunk is processed, the corresponding page is immediately available for translation, even if previous chunks are still pending. This can cause the `ocr_stream` page count to jump (e.g., from 14/34 if the last two chunks are processed quickly). The OCR sub-task's `substage` is `paddle_chunks` (`progress_current/total` = number of recognized pages / total pages). For self-hosted Paddle services, remote URLs, and the official command-line interface, the entire file is submitted, and translation occurs only after the entire OCR process is complete.
- Other providers still perform OCR before translation.
- Tasks with specified page ranges (`ocr.page_ranges` is not empty or `all`) are not processed in parallel; OCR is performed first, followed by translation (starting 2026-11-26; when running in parallel, the page numbering in the translated document may not match the page numbers in the uploaded PDF or the OCR document due to the different page numbering schemes).

During parallel processing, the OCR sub-task transitions to a final state (`succeeded`/`failed`) immediately after completion, without waiting for the translation to finish (starting 2026-11-01; previously, the sub-task would remain in the `normalizing` state until translation was complete). The parent task still waits for translation and rendering to complete.

## Credential Descriptions and Paddle Submission Methods

This section was merged from `backend/api/docs/api-spec/jobs-submission.md` on 2026-11-24.

- The `credential` object for each provider is the sole source of information about the required credentials. Do not guess based on the provider's name. Instead, create a credential with a `kind` matching the `credential_kind` (see [Credentials](../14-Credentials/01-Credentials.md)), and then specify the credential's ID in the `ocr.<reference_field>` field (e.g., `ocr.credential_ref`). `legacy_inline_field` is a temporary inline field name (e.g., `paddle_token`), `field` is its deprecated alias, and `env` is the environment variable on the server. Providers that do not require credentials should have `credential` set to `null`.
- For Paddle, the `ocr.options.transport` parameter can be either `official_http` (default) or `official_cli`. `official_cli` uses the official `paddleocr api` command-line tool installed on the server. This is only for pure OCR tasks (`workflow=ocr`) and only outputs Markdown and coarse-grained structure, without the `bbox` / `prunedResult` information required for translation and rendering. Using `official_cli` for `book` or `translate` tasks will result in a 400 error. Any other value will result in a 400 error. Using `official_cli` does not install PaddleOCR; if the command is not found on the server, the worker will fail.
- The legacy fields `paddle_model` and `paddle_api_url` are still supported for existing providers, while new command-line providers use the `ocr.options` setting.

## Frontend Rules

- Do not hardcode provider parameter tables.
- Generate form fields from the `credential` and `options` objects. Do not create input fields for options with `client_settable: false`.
- Do not display credential input fields when `credential` is `null`.
- Provider-specific, non-key parameters should be written to `ocr.options`.