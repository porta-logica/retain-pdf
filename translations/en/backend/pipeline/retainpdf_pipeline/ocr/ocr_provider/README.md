> English translation of [backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/README.md](../../../../../../../backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/README.md). The Chinese original is authoritative.

# OCR Provider API Documentation

This section describes how to integrate external OCR services without coupling them to the current translation and rendering workflows.

The goals are clear:

- Treat third-party OCR APIs as replaceable providers, not as part of the main process.
- Ensure that MinerU, other OCR APIs, and even local OCR solutions all follow the same integration approach.
- Completely separate "calling the provider API" from "consuming a unified schema."

## Design Boundaries

This section is responsible for:

- Defining the capabilities of OCR providers.
- Defining the minimal abstraction for integrating provider APIs.
- Defining how provider output should be persisted.
- Defining how raw payloads should be adapted to the `document_schema`.

This section is *not* responsible for:

- Translation
- PDF rendering
- Typst
- Content block strategies
- Consuming any provider-specific JSON for business logic.

## Core Principles

1.  The workflow only recognizes a unified schema, not the provider's raw JSON.
    -   The OCR input in the main pipeline is always `document.v1.json`.
    -   The provider's raw JSON should only reside in the provider layer, the adapter layer, and the debugging layer.

2.  A provider API is a "data acquisition layer," not a "business layer."
    -   Its responsibility is to send files, retrieve results, and persist data.
    -   It should not determine translation modes, rendering modes, fonts, formula protection, or block strategies.

3.  Raw data must explicitly pass through an adapter to become normalized.
    -   Any results returned by a provider must first go through `ocr/document_schema/adapters.py`.
    -   `retainpdf_translation/core/ocr` and `render/` should not directly understand provider JSON.

4.  Provider capabilities are mutable, while the unified schema is a stable contract.
    -   Providers may change interfaces, fields, and return formats.
    -   The main pipeline should not react to these changes.

## Recommended Abstraction

If the OCR API layer is to be truly decoupled in the future, it is recommended to break it down into at least the following types of interfaces.

### 1. Provider Capability Declaration

Each provider should declare its capabilities, such as:

-   Whether a token is required.
-   Whether URL parsing is supported.
-   Whether local file uploads are supported.
-   Whether batch processing is supported.
-   Whether callbacks are supported.
-   Whether table/formula support is enabled.
-   Maximum file size.
-   Maximum number of pages.
-   Supported input types.
-   Default output type.

This metadata should not be scattered throughout the workflow logic.

### 2. Provider Task Interface

Standardize on the following actions:

-   `submit_url_task(...)`
-   `submit_file_task(...)`
-   `poll_task(...)`
-   `download_result(...)`
-   `unpack_result(...)`

Note that this is still just the provider API semantics, not the main process semantics.

For example:

-   `submit_*` returns a provider task ID/batch ID.
-   `poll_task` returns the provider's current status.
-   `download_result` returns the raw output, such as a zip file, Markdown, JSON, or HTML.

### 3. Provider Raw Output Conventions

The provider layer is only responsible for organizing the raw results into a stable storage structure, such as:

-   `ocr/provider/<provider-name>/...`
-   `ocr/unpacked/...`
-   `ocr/provider_summary.json`

Do not assume the following in the provider layer:

-   There will always be a `layout.json` file.
-   There will always be a `full.md` file.
-   It will always be a zip file.
-   There will always be tables and formulas.

These should be provider-specific artifacts, not prerequisites for the main process.

### 4. Raw to Schema Adaptation Entry Point

Once the provider's output is persisted, the next step is to do one thing:

-   Call the `document_schema` adapter to produce:
    -   `document.v1.json`
    -   `document.v1.report.json`

At this point, the provider's responsibilities are complete.

## Conclusions Regarding MinerU as a Provider

Based on the current MinerU API documentation, the following can be clarified:

1.  MinerU has two types of APIs:
    -   Precise parsing API: supports tokens, asynchronous operation, tables/formulas, multiple output formats, and batch processing.
    -   Agent lightweight API: requires no login, asynchronous operation, more restrictions, and only provides Markdown.

2.  Neither of these APIs should be directly coupled to the main workflow.
    -   They are simply different provider transport methods or result formats.
    -   They are not the OCR contract for the main pipeline.

3.  Only two types of things from MinerU are suitable for entering the main pipeline:
    -   Raw output files.
    -   Results produced by the adapter in the format of `document.v1`.

4.  The following should not be coupled into the workflow:
    -   The literal value of MinerU's task state.
    -   The details of MinerU's `layout.json` or `content_list_v2.json` fields.
    -   The internal file naming conventions of MinerU's zip files.
    -   MinerU's specific upload methods, batch semantics, or callback details.
    -   MinerU's model version names directly participating in translation/rendering decisions.

## Recommendations for Current Project Implementation

In the current code, you can understand the following:

-   `ocr/ocr_provider/provider_pipeline.py`: This is the stable entry point for the entire provider-backed workflow; scripts, tests, and compatibility patches should use this as a boundary.
-   `ocr/ocr_provider/paddle_api.py`: This handles the Paddle transport, polling, and result download.
-   `ocr/ocr_provider/paddle_markdown.py`: This handles the persistence of Paddle Markdown and image output.
-   `ocr/ocr_provider/paddle_normalize.py`: This is Paddle's own "adapt -> scale -> line padding -> validation -> persistence" (`save_normalized_document_for_paddle`). Scaling and line padding are general, and should be moved to `ocr/document_schema/pdf_geometry.py` by 2026-10-29; only the old name should remain here.
-   `ocr/mineru_provider/`: This is the specific implementation for the MinerU provider, not the "OCR main entry point."
-   `ocr/document_schema/`: This is the layer for the unified OCR contract.
-   `runtime/pipeline/`: This is the business orchestration layer.

In the future, when integrating other OCR APIs, the recommended relationship is:

-   `ocr/ocr_provider/`: Contains the provider integration specifications and shared abstractions.
-   `ocr/mineru_provider/`: A specific implementation of `ocr_provider`.
-   `services/<other_ocr>/`: Specific implementations for other providers.
-   `ocr/document_schema/`: Continues to be the unified normalized contract layer.

In other words:

-   Providers are replaceable.
-   Adapters are extensible.
-   The workflow does not need to understand the differences between providers.

## Recommended Integration Steps

When adding a new OCR provider, follow these steps in order:

1.  Write a provider capability description.
2.  Write the provider API invocation layer.
3.  Persistently store the provider's raw output.
4.  Write a `document_schema` adapter.
5.  Add fixtures and regression tests.
6.  Finally, allow integration into the translation/rendering main line.

## PaddleOCR Official HTTP / Optional CLI Transport

PaddleOCR 3.7 provides CLI, Python SDK, and an official HTTP API that they share.
RetainPDF chooses to call the official HTTP API directly:

-   Submit: `POST /api/v2/ocr/jobs`
-   Query: `GET /api/v2/ocr/jobs/{jobId}`
-   Result: Download the JSONL returned by the task.

The default transport is still `official_http`. It preserves the complete page object of the official JSONL,
so it is still a formal path for block-level bounding boxes, Reader regions, AI references, and translation/rendering.

The lightweight transport is located in `paddle_api.py`. It does not reassemble each page, but completely preserves the original page object in JSONL
and passes it to the current adapter:

-   `layoutParsingResults`
-   `dataInfo`
-   `prunedResult`, Markdown, images/exported resources, and unknown provider extensions.
-   `_meta.source = paddle_jsonl`

The formal name of the transport is `official_http`, and it is the default value. The old stage spec's
`legacy` will continue to map to the same implementation:

```json
{
  "transport": "official_http"
}

- `provider_pipeline.py`: Responsible for distributing stages/providers and ensuring compatibility.
- `drivers.py`: Manages the Python provider registry. New providers should be registered here before being integrated into the main workflow.
- `types.py`: Defines the stable input/output contracts for provider drivers. `OcrProviderResult.artifact_manifest` defines the boundaries of provider outputs.
- For the Rust API, the provider output path is declared in `backend/packages/retainpdf-data/src/ocr_provider/catalog.rs`. Task orchestration should not include provider filenames directly within the workspace.
- For the Rust API, provider transport is distributed by `backend/packages/retainpdf-runner/src/job_runner/ocr_flow/provider_transport.rs`. When adding built-in providers, register the transport handler first.
- New implementations should be moved to separate modules rather than being directly integrated into `provider_pipeline.py`.
- If tests require monkeypatching, the patching points should be kept in `provider_pipeline.py`.
- `ocr/ocr_provider/__init__.py` must explicitly export `provider_pipeline`.
- `paddle_api.py` does not handle normalized schemas.
- `paddle_markdown.py` only handles Markdown/image outputs and does not perform translation or rendering.
- `paddle_normalize.py` only handles saving normalized Paddle documents and does not handle provider transport. Geometry-related code is located in `document_schema/pdf_geometry.py`.
- `local_command_driver.py` is the minimal entry point for local OCR models. It does not depend on the model implementation but only validates the output contract.
- `ocr/document_schema/adapters.py` only manages adapter registration and does not directly import `ocr/mineru_provider/*`. MinerU uses `ocr/document_schema/provider_adapters/mineru/`.
- Default Paddle models and aliases are configured in `backend/config/ocr_providers.json`. Avoid hardcoding version numbers in Python/Rust code.

These constraints have been implemented in:

- `backend/pipeline/devtools/check_pipeline_architecture.py`

This means that if someone attempts to reconnect the `ocr_provider` to the translation/rendering layer or changes the stable entry point to implicit export/direct connection, the local architecture check will fail.

## Local OCR Integration

To integrate a local OCR model, prioritize using the configuration-based `local_command` provider and avoid modifying the translation or rendering code.

Refer to the complete external integration documentation:

```text
docs/api/03-OCR/04-local-command插件.md
```

The core design of this layer is that a local OCR is treated as a "command-line API." RetainPDF starts the command and passes input/output paths through environment variables. The local OCR command reads the PDF, writes the raw payload, or `document.v1.json`.

Runtime configuration:

```bash
export RETAIN_LOCAL_OCR_COMMAND="python /path/to/my_ocr.py"
```

When submitting a task, specify the OCR provider as `local`. The local command will receive these environment variables:

```text
RETAIN_OCR_SOURCE_PDF
RETAIN_OCR_JOB_ROOT
RETAIN_OCR_SOURCE_DIR
RETAIN_OCR_DIR
RETAIN_OCR_PROVIDER_RESULT_JSON
RETAIN_OCR_NORMALIZED_DOCUMENT_JSON
RETAIN_OCR_NORMALIZATION_REPORT_JSON
RETAIN_OCR_PROVIDER_RAW_DIR
RETAIN_OCR_RAW_PAYLOAD_JSON
RETAIN_OCR_RAW_PROVIDER
```

Minimum success conditions:

- Read `RETAIN_OCR_SOURCE_PDF`.
- Write `RETAIN_OCR_NORMALIZED_DOCUMENT_JSON` containing `document.v1.json`.
- Or, write `RETAIN_OCR_RAW_PAYLOAD_JSON` so that RetainPDF can use a `document_schema` adapter to generate `document.v1.json`.
- The exit code must be `0` on success and non-`0` on failure.

Optional:

- Write `RETAIN_OCR_PROVIDER_RESULT_JSON` to save the raw OCR results.
- Write `RETAIN_OCR_NORMALIZATION_REPORT_JSON` to save your diagnostic reports.

If the local command directly writes `document.v1.json`, the driver will add a minimal report/result and validate `document.v1.json`. This ensures that subsequent translation, rendering, and reader APIs only consume a unified schema.

If the local OCR can only output a custom raw JSON format and cannot directly output `document.v1.json`, it is recommended to use the raw artifact mode:

1. First, write the raw JSON to `RETAIN_OCR_RAW_PAYLOAD_JSON`.
2. Create a new adapter in `ocr/document_schema/provider_adapters/`.
3. The adapter generates `document.v1.json`.
4. Specify the adapter name using `RETAIN_OCR_RAW_PROVIDER`.
5. To become a built-in provider, register the provider driver in `ocr/ocr_provider/drivers.py`.

Here's a minimal raw payload example using the built-in `generic_flat_ocr` adapter:

```bash
export RETAIN_LOCAL_OCR_COMMAND="python /path/to/my_ocr.py"
export RETAIN_OCR_RAW_PROVIDER=generic_flat_ocr
```

The external command only needs to write the following structure to `RETAIN_OCR_RAW_PAYLOAD_JSON`:

```json
{
  "provider": "generic_flat_ocr",
  "pages": [
    {
      "page": 1,
      "width": 612,
      "height": 792,
      "unit": "pt",
      "blocks": [
        {
          "type": "text",
          "sub_type": "body",
          "bbox": [72, 72, 420, 120],
          "text": "OCR raw text",
          "lines": [],
          "segments": []
        }
      ]
    }
  ]
}
```

If you have a local HTTP OCR service, avoid directly coupling it to the service's private API. Instead, write a wrapper command: read `RETAIN_OCR_SOURCE_PDF`, request the local HTTP service, convert the returned result to `generic_flat_ocr` or `document.v1`, and write it to the designated path.

## Paddle Model Configuration

Do not hardcode Paddle model versions in the calling layer. The default model and alias are unified in:

```text
backend/config/ocr_providers.json
# The backend workspace maintains provider configurations.
```

The current default is:

```text
PaddleOCR-VL-1.6
```

You can override this using environment variables:

```bash
export RETAIN_OCR_PROVIDER_CONFIG=/path/to/ocr_providers.json
export RETAIN_PADDLE_DEFAULT_MODEL=PaddleOCR-VL-1.6
```

The Rust API also supports:

```bash
export RUST_API_OCR_PROVIDER_CONFIG=/path/to/ocr_providers.json
export RUST_API_PADDLE_DEFAULT_MODEL=PaddleOCR-VL-1.6
```

## Provider Options / Credential Spec / Dynamic Discovery

The visible contracts for OCR providers are unified in:

```text
backend/config/ocr_providers.json
# The backend workspace maintains provider configurations.
```

The frontend and external integration parties should not hardcode which fields a specific provider requires. Instead, they should read:

```http
GET /api/v1/providers/ocr
```

Each provider in the response includes:

- `key`: The provider name used when submitting the task.
- `display_name`: The display name.
- `provider_kind`: `remote`, `local_command`, or `remote_command`.
- `credential`: Credentials and environment variable conventions; can be `null` for local providers.
- `options`: Provider parameter definitions, including `type/default/env/aliases/choices/required/client_settable`. Fields with `client_settable: false` can only be set by the server, and `default` is always `null`.
- `capabilities`: Whether to support URLs, local files, polling, bundling, and formula/table toggles.
- `artifact_layout`: The stable location for the provider's raw outputs.

A typical response structure is:

```json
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
      }
    }
  }
}
```

To add a new local OCR provider, you don't need to modify the main translation/rendering flow. Add it to the configuration first:

```json
{
  "providers": {
    "my_local_ocr": {
      "display_name": "My Local OCR",
      "kind": "local_command",
      "credential": null,
      "options": {
        "command": {
          "type": "string",
          "default": "python /path/to/my_ocr.py"
        },
        "raw_provider": {
          "type": "string",
          "default": "generic_flat_ocr"
        }
      }
    }
  }
}
```

To add a new remote OCR provider, prioritize using `remote_command` and avoid directly integrating the third-party submit/poll/download/retry logic into the Rust main flow. Example configuration:

```json
{
  "providers": {
    "my_remote_ocr": {
      "display_name": "My Remote OCR",
      "kind": "remote_command",
      "credential": {
        "field": "credential",
        "env": "RETAIN_MY_REMOTE_OCR_TOKEN",
        "required_for": ["remote_url", "local_upload"]
      },
      "options": {
        "command": {
          "type": "string",
          "default": "python /path/to/my_remote_ocr.py"
        },
        "raw_provider": {
          "type": "string",
          "default": "generic_flat_ocr"
        }
      }
    }
  }
}
```

The Python provider registry dynamically discovers providers with `kind=local_command|remote_command` and executes them using the same command driver. `command/raw_provider` can only be set by the server (as of 2026-10-22) and the order of reading is:

1. The `options.command.default` / `options.raw_provider.default` value for this provider in the `ocr_providers.json` file (including the built-in `local` provider, which is read each time).
2. `RETAIN_LOCAL_OCR_COMMAND` / `RETAIN_OCR_RAW_PROVIDER`.

The `ocr.options` in the stage spec comes from the task request. `provider_pipeline._args_from_spec` removes keys that can only be set by the server (e.g., `command`, `raw_provider`) from `client_ocr_options` before execution. It doesn't use these keys. The Rust side prevents task creation and spec writing from overriding these values. This is a fallback mechanism.

The command provider receives these stable environment variables:

```text
RETAIN_OCR_PROVIDER
RETAIN_OCR_PROVIDER_KIND
RETAIN_OCR_CREDENTIAL
RETAIN_OCR_SOURCE_PDF
RETAIN_OCR_SOURCE_URL
RETAIN_OCR_JOB_ROOT
RETAIN_OCR_SOURCE_DIR
RETAIN_OCR_DIR
RETAIN_OCR_PROVIDER_RESULT_JSON
RETAIN_OCR_NORMALIZED_DOCUMENT_JSON
RETAIN_OCR_NORMALIZATION_REPORT_JSON
RETAIN_OCR_PROVIDER_RAW_DIR
RETAIN_OCR_RAW_PAYLOAD_JSON
RETAIN_OCR_RAW_PROVIDER
```