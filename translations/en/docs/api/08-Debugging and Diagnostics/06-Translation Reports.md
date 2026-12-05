> English translation of [docs/api/08-调试诊断/06-翻译报告.md](../../../../../docs/api/08-调试诊断/06-翻译报告.md). The Chinese original is authoritative.

# Translation Report

Here are the four original reports generated after a translation task is completed: Translation Diagnostics, Translation Quality Assurance, Refinement, and Layout & Scaling. The Translation Diagnostics report is accessible via the endpoint `/jobs/{job_id}/reports/translation`.  The response is sanitized, similar to the debug endpoint (structured key fields are cleared, and any embedded keys are replaced with `[REDACTED]`).

The other three reports (Translation Quality Assurance, Refinement, and Layout & Scaling) previously had individual endpoints (`reports/translation-qa`, `reports/refine`, and `reports/layout-fit`) for retrieving the entire report. These endpoints were used by RetainPDF's internal AI, but **they were removed on 2026-11-25** (and now return a standard "404 Not Found" error).  There was no active user of these endpoints after the AI was removed on 2026-11-03.

The report files are still located in the `artifacts/` directory of the task. The content can be retrieved using the generic data retrieval endpoint `GET /jobs/{job_id}/data/{dataset}` (see [Task Data](../01-Jobs/04-Job%20Endpoint%20Categories.md)): `qa_violations` reads `translation_qa.v1.json`, `layout_blocks` reads `fit_report.v1.json`, and `refine_fixes`, `escalated`, and `refine_summary` read `refine_report.v1.json`. The following sections describe the content of these files. The `reports/quality` file (Quality Check Card) and the `reports/failure` file (Failure Reason) provide summaries and can be found in the [Failure Structure](01-Failure%20Structure.md); for a detailed analysis of individual translations, see the [Translation Debug API](02-translation-debug.md).

```http
GET /api/v1/jobs/{job_id}/reports/translation
```

Not yet implemented (scheduled for 2026-10-19, see [Error Conventions](../00-Conventions/02-Authentication%20and%20Errors.md#还没产出404):  If the task is in progress and the report has not yet been generated, the endpoint returns a `404` error with `error.details.reason = "not_ready"`, indicating "translation report not ready". If the task does not exist, a standard `404` error is returned.

## Translation Diagnostics

The endpoint `GET /api/v1/jobs/{job_id}/reports/translation` retrieves the file `artifacts/translation_diagnostics.json` and returns a JSON object containing the `job_id` and a `summary`. The `summary` field contains the original file content, including translation statistics, provider statistics, and retry statistics.

```json
{
  "job_id": "20260416034152-d12925",
  "summary": {
    "schema": "translation_diagnostics_v1",
    "counts": {"translated": 412, "kept_origin": 18, "skipped": 97},
    "provider_family": "deepseek",
    "final_status_counts": {"translated": 412, "kept_origin": 18, "skipped": 97}
  }
}
```

## Translation Quality Assurance

The file `artifacts/translation_qa.v1.json` (the `qa_violations` dataset contains a list of issues).  It is generated inline during the translation phase (`generator.mode=inline` - at this point, layout is not yet applied, and `checks.layout_fit` is skipped). After rendering, the layout report is incorporated, and the QA report is recalculated and updated (`generator.mode=post_render`).

```json
{
  "job_id": "20261006023250-703433",
  "report": {
    "schema": "translation_qa.v1",
    "generator": {"mode": "post_render"},
    "checks": {"layout_fit": {"status": "ok", "violation_count": 17}},
    "summary": {"by_severity": {"critical": 0, "major": 17, "minor": 16}},
    "violations": [
      {
        "id": "qa-00015", "check": "omission", "type": "length_ratio_low", "severity": "major",
        "location": {"item_id": "p043-b006", "page_number": 43},
        "evidence": {"length_ratio": 0.0515, "source_excerpt": "…", "translation_excerpt": "…"}
      }
    ]
  }
}
```

To filter and group the results, use the generic data retrieval endpoint `GET /jobs/{job_id}/data/qa_violations`.

## Refinement Report

The file `artifacts/refine_report.v1.json` (the `refine_fixes`, `escalated`, and `refine_summary` datasets are read from this file). The structure is defined in the contract file [`refine-report.v1.schema.json`](../../../../../contracts/refine-report.v1.schema.json) (schema `refine_report_v1`).

The refinement process (identifying errors and making targeted corrections) occurs before the rendering phase. For new tasks, the `translation.refine` setting determines whether refinement is enabled (default is `off`, in which case no report is generated). For completed tasks, the refinement process can be triggered manually using the [retry-stage](../06-Stage%20Operations/02-retry-stage.md) endpoint with the following parameters: `{"stage": "refine", "create_new_job": false}`. This triggers the refinement process without creating a new task.

```json
{
  "job_id": "20261006023250-703433",
  "report": {
    "schema": "refine_report_v1",
    "mode": "review_and_fix",
    "trigger": "manual",
    "scope": {"start_page": 3, "end_page": 5},
    "review": {"findings": [{"item_id": "p043-b006", "category": "omission", "severity": "critical", "origin": "qa"}]},
    "fixes": [{"item_id": "p043-b006", "status": "applied", "revision_id": "rev-…"}]
  }
}
```

A summary of the last refinement session (including the page where the process was stopped) is also available in the `last_refine` section of the actions list for the refinement stage in [`GET /jobs/{job_id}/actions`](../06-Stage%20Operations/01-stage-actions.md).

## Layout & Scaling

The file `artifacts/fit_report.v1.json` (the `layout_blocks` dataset contains a record for each block):
This file contains information about the final font size, scaling ratio, whether the block fell into an emergency tier, whether it overflowed, and page-level and overall summaries. The `status` field indicates whether the layout was successful (`ok`), failed (`failed`), or unavailable (`unavailable`) (e.g., due to downgrading to a simpler rendering path).

```json
{
  "job_id": "20261006023250-703433",
  "report": {
    "schema": "fit_report_v1",
    "status": "ok",
    "summary": {"blocks": 396, "shrunk_blocks": 38, "emergency_blocks": 2, "overflow_blocks": 16},
    "blocks": [
      {"item_id": "p040-b004", "page": 40, "final_font_size": 11.08, "base_font_size": 11.08, "scale": 1.0,
       "tier": "base", "emergency_tier": false, "overflow": true, "overflow_pt": 11.73, "overflow_chars_estimate": 4}
    ]
  }
}
```