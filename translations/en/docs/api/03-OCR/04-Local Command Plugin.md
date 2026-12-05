> English translation of [docs/api/03-OCR/04-local-command插件.md](../../../../../docs/api/03-OCR/04-local-command插件.md). The Chinese original is authoritative.

# local_command Plugin

`local_command` represents the minimal, stable contract for integrating local OCR models with RetainPDF.

It doesn't require you to run an HTTP server; instead, it requires you to provide an executable command. RetainPDF executes this command during the OCR phase, passing the input PDF path, a task directory, and the output file path as environment variables. Your command only needs to perform one task: write the OCR results to a predefined location.

Typical workflow:

```text
RetainPDF job
  -> Starts local_command
  -> Local OCR model / Local HTTP OCR wrapper / Custom script
  -> Writes raw payload or document.v1
  -> RetainPDF validates document.v1
  -> Translation / Rendering proceeds
```

The main process only reads the final `ocr/normalized/document.v1.json` and doesn't directly read your provider's private JSON.

## When to Use

This is suitable for situations where:

- You have a local OCR model, such as PaddleOCR, Marker, MinerU (locally deployed), or a custom layout model.
- You have a local HTTP OCR service but want to integrate it with RetainPDF using a wrapper script.
- You want to quickly validate an OCR provider without modifying the Rust API, translation, or rendering pipeline.

This is not suitable for situations where:

- The provider requires a complex submit/poll/download state machine handled internally by RetainPDF. In such cases, it's better to start with `remote_command` and then create a built-in provider once it's stable.
- You want the downstream process to directly consume your provider's private fields. RetainPDF doesn't support this; you must first convert the data to `document.v1`.

## Provider Configuration

The configuration file (true for Phase3-2 and later):

```text
backend/config/ocr_providers.json
# The development environment previously used a backend/config symlink; this path is not provided in the current repository.
```

Minimal configuration:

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
          "default": "python /opt/retainpdf-ocr/my_ocr.py"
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

Select the provider key when submitting a task:

```json
{
  "ocr": {
    "provider": "my_local_ocr"
  }
}
```

The `command` and `raw_provider` values can only be defined by the server (as of 2026-10-22). The order of precedence is:

1. The default value for this provider in `ocr_providers.json`.
2. The environment variables `RETAIN_LOCAL_OCR_COMMAND` / `RETAIN_OCR_RAW_PROVIDER`.

The `ocr.options.command` / `raw_provider` values in the task request are ignored: a 400 error will be returned when creating the task (`ocr.options.command is server-owned; ...`); values previously stored in the task request will be removed during re-execution; even if present in the stage spec, the pipeline will not use them. The previous point about "provider options in the task request or stage spec" meant that being able to call `POST /jobs` would allow the server to run arbitrary commands, which is no longer the case. The `GET /api/v1/providers/ocr` API does not expose these options; they are `client_settable: false` and `default: null`.

## Command Invocation Contract

RetainPDF executes your command in the root directory of the job:

```text
cwd = RETAIN_OCR_JOB_ROOT
```

The command is executed via the shell, so the configuration can be:

```text
python /opt/retainpdf-ocr/my_ocr.py
```

Or:

```text
/opt/retainpdf-ocr/bin/run_ocr --model local-v1
```

Exit code semantics:

- `0` indicates that the OCR command was successful, and RetainPDF proceeds to check the output file.
- A non-zero exit code indicates an OCR phase failure, and stderr/stdout will be included in the task log.

stdout/stderr semantics:

- You can output human-readable logs.
- Do not write the main OCR result only to stdout.
- The main OCR result must be written to the file path specified by the environment variable.

## Input Environment Variables

The command receives these stable environment variables during execution:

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

Common field explanations:

| Variable | Description |
|---|---|
| `RETAIN_OCR_SOURCE_PDF` | The local path to the input PDF. This is always present for ordinary local upload tasks. |
| `RETAIN_OCR_SOURCE_URL` | The original URL when the input is from a URL.  This is typically not needed for `local_command`. |
| `RETAIN_OCR_JOB_ROOT` | The root directory of the current job. |
| `RETAIN_OCR_SOURCE_DIR` | The source directory. For URL-based tasks, the plugin must place the final PDF in this directory. |
| `RETAIN_OCR_DIR` | The OCR phase directory. |
| `RETAIN_OCR_NORMALIZED_DOCUMENT_JSON` | The target path for writing `document.v1.json` directly. |
| `RETAIN_OCR_RAW_PAYLOAD_JSON` | The target path for writing the raw payload. |
| `RETAIN_OCR_RAW_PROVIDER` | The name of the adapter corresponding to the raw payload, such as `generic_flat_ocr`. |
| `RETAIN_OCR_PROVIDER_RESULT_JSON` | An optional provider result summary. |
| `RETAIN_OCR_NORMALIZATION_REPORT_JSON` | An optional normalization report. |
| `RETAIN_OCR_CREDENTIAL` | The credentials parsed by the backend.  This is empty if there are no credentials. |

## Output Method A: Directly Writing `document.v1`

If you want to directly generate the unified document structure of RetainPDF, write to:

```text
$RETAIN_OCR_NORMALIZED_DOCUMENT_JSON
```

The file content must be `document.v1.json`. Detailed fields are defined in the [Document Schema Documentation](../../../backend/pipeline/retainpdf_pipeline/ocr/document_schema/README.md).

This method is the most stable but has the highest integration cost. It is suitable for OCR providers that require deep integration.

After the command is successful, RetainPDF will:

1. Validate `document.v1.json`.
2. If `document.v1.report.json` does not exist, automatically create a minimal report.
3. If `result.json` does not exist, automatically create a provider summary.
4. Ensure that translation/rendering only reads `document.v1.json`.

## Output Method B: Writing a Raw Payload

It is recommended to use the raw payload mode first. Your command should write to:

```text
$RETAIN_OCR_RAW_PAYLOAD_JSON
```

Then, RetainPDF uses the adapter corresponding to `RETAIN_OCR_RAW_PROVIDER` to convert the data to `document.v1.json`.

The minimal built-in adapter is:

```text
generic_flat_ocr
```

It is suitable for general OCR output in the format of "page -> block -> bbox + text".

### `generic_flat_ocr` schema

Minimal structure:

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

Field explanations:

| Field | Required | Description |
|---|---|---|
| `provider` | Yes | Must be `generic_flat_ocr`. |
| `pages` | Yes | An array of pages. |
| `pages[].width` / `height` | Yes | Page dimensions. Use the OCR's own units (pixels are also acceptable). Starting 2026-10-29, the backend will scale the entire page coordinates proportionally based on the dimensions of the original PDF page to PDF point (the same as MinerU and Paddle). Therefore, the width and height must be in the same coordinate system as the bbox, and the number of pages cannot be greater than the number of pages in the original PDF (an error will occur if it is greater). |
| `pages[].unit` | No | Default is `pt`. |
| `blocks[].type` | No | Default is `text`. Blocks that are not text will not be included in the translation. |
| `blocks[].sub_type` | No | Default is `body`. Common values include `title`, `heading`, `abstract`, `body`, `footnote`, and `reference_entry`. |
| `blocks[].bbox` | Yes | `[x0, y0, x1, y1]`. Coordinates must be in the same coordinate system as the page dimensions. |
| `blocks[].text` | Yes | OCR text. |
| `blocks[].lines` | No | Line-level structure. Providing this information is recommended for directory listings, tables, and other structured content. |
| `blocks[].segments` | No | Inline segments. Use this to provide information about formulas, styles, or tokens. |

The `sub_type` affects the default behavior:

- `body`, `abstract`, and `heading` are included in the translation.
- `footnote`, `reference_entry`, `header`, `footer`, and `page_number` are excluded from the main text translation by default.
- If your provider can identify directories, lists, or titles, it should explicitly express this in the adapter or raw payload, rather than letting the rendering layer guess.

## Minimal `my_ocr.py` Example

The following example does not represent a real OCR process; it only demonstrates how the plugin should read and write paths:

```python
import json
import os
from pathlib import Path


def main() -> None:
    source_pdf = Path(os.environ["RETAIN_OCR_SOURCE_PDF"])
    target = Path(os.environ["RETAIN_OCR_RAW_PAYLOAD_JSON"])
    target.parent.mkdir(parents=True, exist_ok=True)

    # TODO: Call your local OCR model here.
    payload = {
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
                        "text": f"OCR result from {source_pdf.name}",
                        "lines": [],
                        "segments": [],
                    }
                ],
            }
        ],
    }
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
```

Runtime configuration:

```bash
export RETAIN_LOCAL_OCR_COMMAND="python /opt/retainpdf-ocr/my_ocr.py"
export RETAIN_OCR_RAW_PROVIDER=generic_flat_ocr
```

## Handling Existing Local HTTP OCR Services

It is still recommended to use a `local_command` wrapper. RetainPDF does not define the specific format of your local HTTP API; it only defines the input and output of the wrapper.

Example:

```python
import json
import os
from pathlib import Path

import requests


def main() -> None:
    source_pdf = Path(os.environ["RETAIN_OCR_SOURCE_PDF"])
    target = Path(os.environ["RETAIN_OCR_RAW_PAYLOAD_JSON"])
    target.parent.mkdir(parents=True, exist_ok=True)

    with source_pdf.open("rb") as file:
        response = requests.post(
            "http://127.0.0.1:8000/ocr",
            files={"file": (source_pdf.name, file, "application/pdf")},
            timeout=600,
        )
    response.raise_for_status()

    # The local HTTP service should ideally return `generic_flat_ocr` directly. If not, convert it here.
    payload = response.json()
    target.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
```

This way, the third-party only needs to maintain its own OCR service and the wrapper, without requiring RetainPDF to understand each service's private HTTP API.

## URL Input Considerations

For ordinary local upload tasks, the `RETAIN_OCR_SOURCE_PDF` environment variable is provided.

If the task comes from a URL, only the following variable may be available:

```text
RETAIN_OCR_SOURCE_URL
```

In this case, the plugin must download or materialize the final PDF to:

```text
$RETAIN_OCR_SOURCE_DIR/*.pdf
```

Otherwise, the subsequent translation and rendering will fail because there is no local PDF source.

## Error Handling

The plugin should adhere to the following rules:

- If parameters are invalid, the OCR service is unavailable, or the output cannot be generated, exit with a non-zero exit code.
- Diagnostic information should be written to stderr or stdout.
- Do not generate a partial JSON file and then exit with a zero exit code.
- If exiting with a zero exit code, you must write at least one of `RETAIN_OCR_NORMALIZED_DOCUMENT_JSON` or `RETAIN_OCR_RAW_PAYLOAD_JSON`.

RetainPDF will also check:

- Whether the output file exists.
- Whether the raw payload can be recognized by the adapter.
- Whether `document.v1.json` passes the schema validation.

## Debugging Checklist

When integrating a local OCR provider, check the following:

- The `kind` in the provider configuration is `local_command`.
- The `command` can be executed by the backend user.
- The input PDF is read from `RETAIN_OCR_SOURCE_PDF` (do not hardcode the path).
- The output is written to `RETAIN_OCR_RAW_PAYLOAD_JSON` or `RETAIN_OCR_NORMALIZED_DOCUMENT_JSON`.
- The `provider` in the raw payload and the `RETAIN_OCR_RAW_PROVIDER` environment variable match.
- The bbox coordinates and page `width/height` use the same unit (the backend scales the entire page coordinates proportionally based on the dimensions of the original PDF, as described in the field table above).
- If writing `RETAIN_OCR_NORMALIZED_DOCUMENT_JSON` directly, do not scale the coordinates; this file must already be in PDF point units.
- Page numbers, block order, and bbox should not be empty or reversed.
- If the command fails, exit with a non-zero exit code (do not silently ignore the error).

## Boundaries with Built-in Providers

Adding a local OCR provider does not require modifying:

- The translation module
- The rendering module
- The main process of the Rust job runner

You only need to add a new:

```text
backend/pipeline/retainpdf_pipeline/ocr/document_schema/provider_adapters/<your_provider>/
```

when your provider's output cannot be expressed by `generic_flat_