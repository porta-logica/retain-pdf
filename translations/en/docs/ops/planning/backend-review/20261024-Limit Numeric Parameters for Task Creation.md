> English translation of [docs/ops/planning/backend-review/20261024-建任务的数字参数加上限.md](../../../../../../docs/ops/planning/backend-review/20261024-建任务的数字参数加上限.md). The Chinese original is authoritative.

# Setting Upper Limits for Numerical Parameters in Task Creation

Server-side engineering review L1 (see [Server-side Engineering Review](20261024-Backend%20Engineering%20Review.md)).

## Previously

In `retainpdf-jobs/src/lifecycle/validation.rs`, only the lower limits were checked (non-negative, positive).  It was possible to set `translation.workers=100000`, which would then be passed to the Python thread pool and upstream models.
`timeout_seconds` could be set to values spanning decades. While this had minimal impact on single-user deployments, it could become a problem when the service was exposed externally, acting as an amplifier.

## Currently

If a value exceeds the upper limit of 400, the `message` will be `<field> must be at most <upper limit>`. The lower limits remain unchanged.

| Field | Upper Limit | Justification |
|---|---|---|
| `translation.workers` | 256 | The built-in service provider has a maximum concurrency of 100 (in `retainpdf-config/providers.rs`). The frontend enforces this limit based on the service provider's maximum (defaulting to 100). |
| `translation.batch_size`, `translation.classify_batch_size` | 1000 | A batch of tens of items is typical. |
| `render.compile_workers` | 64 | `0` means automatic. |
| `render.pdf_compress_dpi` | 1200 | `0` means no compression. |
| `runtime.timeout_seconds`, `runtime.no_output_timeout_seconds` | 604800 (one week) | The default is 1800 seconds, which is sufficient for processing an entire book for several hours. |

The validation for the translation-related fields is in `validate_translation_modes`, the validation for the rendering options is in `validate_render_options`, and the validation for runtime limits is in `validate_runtime_limits`, which is shared across all task creation paths.
The platform's maximum concurrency for multi-user mode ( `translation_max_workers`) continues to enforce a lower limit on concurrency before validation.

## Not Implemented

- The `maximum` value was not added to the JSON Schema in the contracts (`contracts/`).  This is because the frontend is unlikely to send such large values, and backend validation provides a safety net.
- Other numerical parameters (page range, glossary entry count, etc.) have their own semantic checks, which were not modified in this change.

## Testing

`retainpdf-jobs` `lifecycle::validation`: The default values pass all three validations.  Values that reach the upper limit are allowed, while values that exceed the limit trigger an error message indicating the field name and the upper limit.