> English translation of [docs/core/paddle_ocr_api/05_adapter_checklist.md](../../../../../docs/core/paddle_ocr_api/05_adapter_checklist.md). The Chinese original is authoritative.

# 05 Adapter Checklist

## Task Definition

When assigning someone to adapt Paddle OCR, it is recommended to follow the delivery process outlined below:

### Input

- Original Paddle OCR JSON data
- At least one minimal fixture
- At least one more complete fixture

### Output

- A registrable Paddle adapter
- `document.v1` output
- Corresponding documentation
- Corresponding tests

## File Scope

Files that can be modified:

- `docs/core/paddle_ocr_api/*`
- `backend/pipeline/retainpdf_pipeline/ocr/document_schema/provider_adapters/paddle/*`
- `backend/pipeline/retainpdf_pipeline/ocr/document_schema/adapters.py`
- `backend/pipeline/retainpdf_pipeline/ocr/document_schema/providers.py`
- `backend/pipeline/devtools/tests/document_schema/fixtures/*`
- `backend/pipeline/devtools/tests/document_schema/regression_check.py`

Files that should not be modified:

- `backend/translation/retainpdf_translation/*` (translation packages) and `backend/pipeline/retainpdf_pipeline/translate/*` (translation worker shell)
- `backend/pipeline/retainpdf_pipeline/render/*`
- `backend/pipeline/retainpdf_pipeline/runtime/pipeline/*`

Exceptions:

- Modifications to the `document_schema` are only allowed after a proposal is submitted and approved, and only when new, stable fields are truly required in the main contract.

## Integration Order

1. Confirm the original return format of Paddle.
2. Analyze top-level, page-level, and block-level fields.
3. Clearly define the mapping of fields.
4. Implement the detector.
5. Implement the adapter.
6. Implement the `continuation_hint` mapping.
7. Create fixtures.
8. Run regression tests.
9. Update documentation.

## Acceptance Commands

The current entry point for running regression tests is the pytest suite. `regression_check.py` is still a tool for diagnosing fixtures and adapters, but it references a removed translation private helper and should not be used as an acceptance gate until it is fixed.

```bash
PYTHONPATH=backend/pipeline uv run --project backend \
  python -m pytest backend/pipeline/devtools/tests/document_schema -q
PYTHONPATH=backend/pipeline uv run --project backend \
  python -m pytest backend/pipeline/devtools/tests/translation -q
```

## Mandatory Checks

- Is the provider detection stable?
- Does the `document.v1` output pass schema validation?
- Is `source.provider` correctly written as `paddle`?
- Do `type/sub_type/tags/derived` conform to the current contract?
- Does `metadata/source` preserve the necessary trace information?
- Is `continuation_hint` only written when it is reliable?
- Is the `skip_translation` flag only applied to the blocks that should be skipped?

## Delivery Instructions Template

When submitting, the adapter developer should at least specify:

1. Which Paddle API return format is supported.
2. Which fixtures were used.
3. Which field mappings were added or modified.
4. Which Paddle fields were intentionally not integrated.
5. Whether `continuation_hint` was written.
6. The test commands and their results.