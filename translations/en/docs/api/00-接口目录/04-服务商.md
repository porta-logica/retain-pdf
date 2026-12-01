> English translation of [docs/api/00-接口目录/04-服务商.md](../../../../../docs/api/00-接口目录/04-服务商.md). The Chinese original is authoritative.

# Model and OCR Service Providers

<!-- Generated from the API registration table (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs.  Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

8 APIs. Belongs to the [API Directory](../00-API Directory.md); see that file for the values of "Who can use," "Responsible party," and "Who is using." The prefix `/api/v1` is omitted from the addresses.

| Method | Address | Who can use | Responsible party | Who is using | Description | Old Address | Handler Function |
|---|---|---|---|---|---|---|---|
| GET | `/providers/ocr` | signed | providers | none | List of available OCR service providers. |  | `providers::list_ocr_providers` |
| GET | `/providers/error-codes` | signed | providers | web | Error code directory for various OCR and translation model service providers (meaning, user-facing messages, and how we handle them). Can be filtered by type, vendor, code, and HTTP status. |  | `providers::list_provider_error_codes` |
| POST | `/providers/mineru/validate-token` | admin | providers | web, cli | Validates the MinerU token. |  | `providers::validate_mineru_token` |
| POST | `/providers/paddle/validate-token` | admin | providers | web, cli | Validates the Paddle token. |  | `providers::validate_paddle_token` |
| POST | `/providers/deepseek/validate-token` | admin | providers | web, cli | Validates the DeepSeek API key. |  | `providers::validate_deepseek_token` |
| POST | `/providers/deepseek/balance` | admin | providers | web, cli | Queries the DeepSeek balance. |  | `providers::query_deepseek_balance` |
| POST | `/providers/translation/models` | admin | providers | web | Retrieves the list of models from the translation API. |  | `providers::list_translation_models` |
| POST | `/providers/translation/ask` | admin | providers | none | Queries a translation model once, and can include an image. |  | `providers::ask_translation_model` |