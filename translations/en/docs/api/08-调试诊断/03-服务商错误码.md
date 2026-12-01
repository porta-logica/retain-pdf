> English translation of [docs/api/08-调试诊断/03-服务商错误码.md](../../../../../docs/api/08-调试诊断/03-服务商错误码.md). The Chinese original is authoritative.

# Service Provider Error Codes

(Added 2026-11-23) This document lists error codes for various OCR service providers (PaddleOCR, MinerU, GLM-OCR) and translation model providers (OpenAI, Anthropic, DeepSeek, Zhipu, Alibaba Cloud, OpenCode).

The official documentation includes a directory of error codes, providing definitions, user-facing messages, and a mapping between RetainPDF's internal error codes and the corresponding upstream error categories ( `failure_code` ). This mapping is intended for use by the frontend to display more specific messages when tasks fail. The frontend failure card was updated on 2026-11-23 ( `by(web)`).

- **Contract:** `[provider-error-codes.v1](../../../../../contracts/provider-error-codes.v1.schema.json)` (The frontend imports the type from `@retainpdf/contracts/provider-error-codes` and uses the function `listProviderErrorCodes`).
- **Data:** `backend/packages/retainpdf-providers/error-codes/` (Each provider has its own file, organized into `ocr/` and `llm/` directories). The data is embedded at compile time and does not interact with the database.
- **Summary Table and Gaps:** [Service Provider Error Codes (Reference)](../../reference/error-codes/README.md). This table summarizes the error codes for each provider and is used to generate the data served via the API.

```http
GET /api/v1/providers/error-codes
GET /api/v1/providers/error-codes?kind=ocr
GET /api/v1/providers/error-codes?provider=glm_ocr&code=1113
GET /api/v1/providers/error-codes?provider=deepseek&http_status=402
```

Requires authentication ( `signed` ). No pagination is used (9 providers, over 200 error codes, all returned at once).

## Filtering

| Parameter | Description |
|---|---|
| `kind` | `ocr` or `llm`. Any other value returns 400. |
| `provider` | Provider ID: `paddle`, `mineru`, `glm_ocr`, `openai`, `anthropic`, `deepseek`, `zhipu`, `qwen`, `opencode`.  The provider ID for OCR should match the `ocr.provider` value used when creating the task.  If an unrecognized ID is provided, the API returns 200 with an empty `vendors` array. |
| `code` | Exact match for the `code`, `aliases`, or `id` (case-sensitive) of an error code. This can be used to directly provide the `provider_code` from a failed task. |
| `http_status` | Returns entries that contain the specified HTTP status code. Used for providers (e.g., DeepSeek) that do not provide specific error codes. |

- Providing an unrecognized parameter returns 400.
- Filtering applies only to the `vendors` and `vendors[].entries` arrays. The `categories` and `failure_codes` arrays are always returned in full.
- If `code` or `http_status` are provided, entries that do not match any provider will not be returned, resulting in an empty `vendors` array.

## Response

The `data` field contains a `ProviderErrorCatalogueView` object:

| Field | Description |
|---|---|
| `schema` | Fixed value: `provider-error-codes.v1` |
| `categories[]` | 16 upstream error categories: `id`, `label_zh`, `description_zh`, `retryable`, a general user hint (`user_hint_zh`), and a mapping to RetainPDF's `failure_codes` (the first element is the primary name), and a note (`note_zh`). |
| `failure_codes[]` | RetainPDF's internal error codes: `failure_code`, `producer`, `summary_zh`, `retryable`, `issues`, `note_zh`, and fields for resuming a task (`resume_from`, `recovery_hint`). |
| `vendors[]` | Provider information, listed in order: OCR followed by translation models: `id`, `label`, `kind`, hostnames (`hosts`), source information (`sources`), error shape description (`error_shape_zh`), disambiguation rules (`how_to_distinguish_zh`), overall handling summary (`handling_summary_zh`), notes (`notes_zh`), issues (`issues`), related documentation (`related_docs`), and detailed error entries (`entries`). |
| `vendors[].entries[]` | Provider-specific error details: `id` (unique within the provider), `code` ( `null` if not available), `aliases`, `http_status`, `type`, `category`, `retryable`, meaning in Chinese (`meaning_zh`), meaning in English (`meaning_en`), a user-facing message (`user_hint_zh`), a source URL (`source_url`), and RetainPDF's handling information (`retainpdf_handling`). |
| `retainpdf_handling` | RetainPDF's internal handling information: `status` (`ok` / `gap` / `fixing` / `not_applicable`), `action` (`retry` / `fail_fast` / `stop_translation` / `auto_adjust` / `fail_block` / `not_applicable`), the final `failure_code`, a summary (`summary_zh`), a description of missing data (`gap_zh`), priority (`high` / `medium` / `low`), code paths (`code_paths`), and issues (`issues`). |

Example ( `?provider=glm_ocr&code=1113` ):  The `categories` and `failure_codes` arrays are actually returned in full; the example shows only one entry from each for brevity.  Long text is truncated.

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "schema": "provider-error-codes.v1",
    "categories": [
      {
        "id": "billing",
        "label_zh": "Insufficient funds or balance",
        "description_zh": "Account balance depleted, insufficient funds, no resource packages, or the subscription has expired.",
        "retryable": false,
        "user_hint_zh": "Recharge or renew your subscription in the service provider's control panel. Retrying before recharging will still fail.",
        "failure_codes": [
          "upstream_quota_exhausted"
        ],
        "note_zh": "Only HTTP 402 and GLM-OCR's specific error codes will fall into this category; OpenAI, Zhipu, and Alibaba Cloud use 429 for rate limiting, and Anthropic uses 400 for insufficient funds, which are now treated as rate limiting or generic 400 errors (a gap).",
        "note_zh": "Only HTTP 402 and GLM-OCR specific error codes fall into this category; OpenAI, Zhipu, and Alibaba Cloud use 429 for rate limiting, and Anthropic uses 400 for insufficient funds, which are now treated as rate limiting or generic 400 errors (a gap)."
      }
    ],
    "failure_codes": [
      {
        "failure_code": "upstream_quota_exhausted",
        "producer": "python",
        "summary_zh": "Upstream account balance insufficient (402) / Upstream account balance or quota insufficient",
        "retryable": false,
        "issues": [
          164
        ],
        "note_zh": "HTTP 402, agent engine's QuotaExhausted, GLM-OCR's GlmOcrQuotaExhausted (Zhipu 429 + 1113, 1308–1321, etc.).",
        "resume_from": null,
        "recovery_hint": "The upstream account balance is insufficient or there are insufficient funds. Recharging before retrying will still fail. Please recharge or check your account balance before retrying; the process will restart from the beginning."
      }
    ],
    "vendors": [
      {
        "id": "glm_ocr",
        "label": "GLM-OCR (Zhipu layout_parsing)",
        "kind": "ocr",
        "hosts": [
          "open.bigmodel.cn",
          "api.z.ai"
        ],
        "sources": [
          {
            "title": "GLM-OCR Model Guide (Zhipu Open Platform)",
            "url": "https://docs.bigmodel.cn/cn/guide/models/vlm/glm-ocr",
            "fetched_at": "2026-11-23"
          }
        ],
        "error_shape_zh": "Synchronous interface POST /api/paas/v4/layout_parsing (op…",
        "how_to_distinguish_zh": [
          "429 must be checked against the business code error.code: 1302 and 1305 indicate rate limiting/overload (retry); 1113 indicates insufficient funds; 1308–1321, 1309, 1311, 1313–1315 indicate package, quota limit, or key type issues, and retrying for a short time will not work."
        ],
        "handling_summary_zh": "Python: parse_pdf in glm_ocr_api.py is retried…",
        "notes_zh": [
          "…"
        ],
        "issues": [
          {
            "number": 164,
            "summary_zh": "Zhipu 429 / 1113 is treated as rate limiting and retried 5 times (fixed on 2026-11-23: the process stops immediately if the quota is exceeded)."
          }
        ],
        "related_docs": [],
        "entries": [
          {
            "id": "1113",
            "code": "1113",
            "aliases": [],
            "http_status": [
              429
            ],
            "type": "zhipu_business_code",
            "category": "billing",
            "retryable": false,
            "meaning_zh": "Insufficient account balance or no resource package (although it is 429, it is not a rate limit)",
            "meaning_en": "Insufficient balance or no resource package (429 but not a rate limit)",
            "user_hint_zh": "The Zhipu account balance or resource package is insufficient. Please recharge or switch to an API key with sufficient balance before retrying.",
            "source_url": "https://docs.z.ai/api-reference/api-code",
            "retainpdf_handling": {
              "status": "ok",
              "action": "fail_fast",
              "failure_code": "upstream_quota_exhausted",
              "summary_zh": "In the FAIL_FAST_CODES: the process stops immediately, throws GlmOcrQuotaExhausted, reports the reason in Chinese, the HTTP status code, and the business code, categorized as \"Upstream account balance or quota insufficient\", and retrying is not possible (#164 fixed).",
              "gap_zh": null,
              "priority": null,
              "code_paths": [
                "backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/glm_ocr_api.py",
                "backend/pipeline/retainpdf_pipeline/foundation/shared/structured_errors.py"
              ],
              "issues": [
                164
              ]
            }
          }
        ]
      }
    ]
  }
}
```

## Mapping Task Failure to an Error Code

When a task fails, the following information is available: `failure_code`, `failed_stage`, `provider`, `provider_code`, and `upstream_host`.

1.  **OCR Stage:** The provider ID for the OCR stage is determined by the `request_payload.ocr.provider` value used when creating the task (`paddle`, `mineru`, or `glm_ocr`).  Only Paddle and MinerU provider names are recognized directly; Python workers report `ocr` instead of the provider name.  Combine the `provider` from the failure with the `provider_code` from the failure to construct the query: `?provider=…&code=…`. This displays the `user_hint_zh` from the matching error code entry.
2.  **Translation Stage:** In the translation stage, the `provider` field typically does not include the service provider's specific code or HTTP status. If the `upstream_host` is available, use it to identify the provider (e.g., `open.bigmodel.cn` is `glm_ocr` for OCR and `zhipu` for translation).  Future task failure reports may include the HTTP status code.  Consult the handover documentation for details.
3.  **No Matching Entry Found:** If no matching entry is found, use the `failure_code` to find the corresponding `failure_codes[].recovery_hint` or the `user_hint_zh` for the appropriate category.