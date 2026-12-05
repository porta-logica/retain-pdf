> English translation of [docs/api/14-凭据/01-凭据.md](../../../../../docs/api/14-凭据/01-凭据.md). The Chinese original is authoritative.

# Credentials

Service provider keys (e.g., API keys for translation models, tokens for OCR services) are stored in a backend credential vault. Clients reference these keys using an opaque identifier, `credential_ref`. **Keys are read-only:** No plaintext or recoverable encoded values are returned in any response.

See the [Credentials section of the API documentation](../00-API%20Index/03-Credentials.md) for a list of available endpoints (available only to administrators in a multi-user environment). The schema for credentials is defined in [`credentials.v1.schema.json`](../../../../../contracts/credentials.v1.schema.json). Implementation details for storage and locking are described in [Internal design of the library and credentials](../../core/api/library-internals.md#凭据库).

## API Endpoints

```http
GET    /api/v1/credentials
POST   /api/v1/credentials
GET    /api/v1/credentials/{credential_ref}
PUT    /api/v1/credentials/{credential_ref}
DELETE /api/v1/credentials/{credential_ref}?expected_revision=&force=
```

### Metadata for a single credential

```json
{
  "credential_ref": "cred_0123456789abcdef",
  "kind": "translation_api_key",
  "provider": "deepseek",
  "label": "Primary Translation",
  "configured": true,
  "revision": 3,
  "created_at": "…",
  "updated_at": "…"
}
```

The `secret` field is not present.

- `credential_ref`: Starts with "cred_", followed by 1-64 lowercase letters, numbers, underscores, or hyphens. Invalid format returns a `400` error.
- `kind`: Two recognized values: `translation_api_key` (`translation.credential_ref`) and `ocr_provider_token` (`ocr.credential_ref`). The `provider` field must match the corresponding `ocr.provider` value (case-insensitive comparison after removing leading/trailing whitespace). The endpoint itself only requires it to be 1-64 lowercase letters, numbers, underscores, or hyphens (it will be converted to lowercase).
- `provider`: Maximum 128 bytes. `label`: Maximum 256 bytes. Cannot contain control characters. `secret`: Must not be empty after removing leading/trailing whitespace, maximum 8192 bytes, and cannot contain NUL characters. Invalid values return a `400` error.

### Listing and retrieving a single credential

- `GET /credentials`: Returns `{credentials: [...], revision}`, where `revision` is the revision number of the entire credential vault. **Does not accept any query parameters:** The previous `?include_values=true` parameter, which returned all plaintext values, was removed on 2026-10-22. Using it (or any other parameter) now results in a `400` error (``unknown field `include_values`, … in the query string``).
- `GET /credentials/{credential_ref}`: Returns `{credential, revision}`. Returns a `404` error if the credential does not exist.

### Creating a credential

```json
{ "kind": "translation_api_key", "provider": "deepseek", "label": "…", "secret": "sk-…", "expected_revision": 12 }
```

Returns `{credential, revision}`. `expected_revision` (optional) is used for optimistic locking at the credential vault level and results in a `409 CREDENTIAL_VAULT_REVISION_CONFLICT` error if it is outdated.

### Updating a credential

```json
{ "provider": "…", "label": "…", "secret": "…", "kind": "translation_api_key", "expected_credential_revision": 3 }
```

- All fields are optional. Providing no fields results in a `400` error (`credential update is empty`). `provider`, `label`, and `secret` can be modified.
- **The `kind` field cannot be changed:** Providing the same value (after removing leading/trailing whitespace and converting to lowercase) is allowed. Changing it to a different value results in a `400` error. Attempting to change the `kind` of a credential that is referenced by a task will result in a `CREDENTIAL_KIND_MISMATCH` error. You must create a new credential in this case.
- Concurrency protection: New clients can provide `expected_credential_revision` (the revision number of this specific credential) to prevent updates from other clients. An outdated `expected_credential_revision` results in a `409 CREDENTIAL_REVISION_CONFLICT` error. Older clients use the credential vault-level `expected_revision`. If both are provided, the `expected_credential_revision` takes precedence.
- Validation order: `404` (credential not found) → `400` (invalid `kind`) → `409` (vault-level revision outdated) → `409` (credential-level revision outdated).

### Deleting a credential

`DELETE /credentials/{credential_ref}`. The query string accepts `expected_revision` and `force`. Returns `{credential_ref, deleted, revision}`.

- By default, deletion is rejected if any tasks (including completed tasks) are referencing the credential. This results in a `409 CREDENTIAL_IN_USE` error. The response does not reveal which tasks are referencing the credential or how many there are. Starting on 2026-11-03, references in AI runtime configurations are no longer checked.
- Use `force=true` to proceed with deletion after confirming the impact. Tasks that reference the deleted credential will no longer be retriable.

## Usage when creating a task

- New clients: First, create a new credential using `POST /credentials`, then include the `translation.credential_ref` or `ocr.credential_ref` in the task definition.
- Inline `translation.api_key`, `ocr.mineru_token`, `ocr.paddle_token`, and `ocr.options.credential|token|api_key` for provider-specific configurations are supported for compatibility, but should not be used as a long-term solution.
- Providing both an inline key and a `credential_ref` is not allowed (`400` error).
- Validation during task creation: Invalid format returns `400 CREDENTIAL_REF_INVALID`, non-existent returns `404 CREDENTIAL_REF_NOT_FOUND`, incorrect `kind` returns `400 CREDENTIAL_KIND_MISMATCH`, incorrect OCR provider returns `400 CREDENTIAL_PROVIDER_MISMATCH`, and inability to read the credential vault returns `500 CREDENTIAL_VAULT_UNAVAILABLE`.
- Requests that reuse existing OCR products (without performing a full OCR operation) do not require an OCR credential. Inline OCR keys are ignored in these cases.
- The `request_payload` in task details, events, and diagnostics contains only sanitized requests: inline key fields are always empty strings. The presence of configured keys can be determined by checking the `*_configured` flags (`translation.api_key_configured`, `ocr.mineru_token_configured`, `ocr.paddle_token_configured`). The `credential_ref` itself is not a secret and is returned as is.
- `GET /providers/ocr`: Each provider's `credential` field describes how to provide credentials: `credential_kind`, `reference_field` (`credential_ref`), `legacy_inline_field` (for compatibility with older inline field names; the `field` attribute is deprecated), `env`, and `required_for`. Providers that do not require credentials have `credential: null`. Do not guess the credential field name based on the provider name; see [OCR Provider List](../03-OCR/01-Provider%20List.md).
- Overrides for retries can switch between an inline key and a `credential_ref`. The inline key that is replaced will be discarded before being committed.

## Inline Keys during Task Creation

For clients that are still providing inline keys (e.g., using a key stored in the browser), the key is not stored in the task itself: instead, it is imported into the credential vault and becomes a **managed credential** (which is not visible in the response). The task only stores a reference to the managed credential. Managed credentials with the same `kind`, `provider`, and value are reused to avoid creating duplicates.

Managed credentials are automatically deleted when **no tasks are referencing them**. This happens:

- After deleting a task (`DELETE /jobs/{job_id}`).
- After deleting a document (`DELETE /documents/{document_id}`, which deletes all tasks associated with that document).
- After retrying a failed `<job_id>-ocr` subtask that was no longer referenced.

If a new inline key is provided through overrides, it is also imported as a managed credential; the original credential is not deleted because of this retry. It will only be deleted when all referencing tasks are deleted, or when it is manually deleted.

Until then, even if the user deletes the key in their browser, the key remains on the server because tasks that reference it require it for retries or resuming. To remove the key from the server, list the managed credentials using `GET /credentials` and delete them using `DELETE /credentials/{credential_ref}` (add `force=true` if any tasks are still referencing them). Tasks that reference the deleted credential will no longer be retriable.

Explicitly updating a managed credential with `PUT` converts it to a user-managed credential, after which it will no longer be automatically deleted. User-created credentials are never automatically deleted.

## Errors

| `error.code` | HTTP | When |
|---|---:|---|
| `CREDENTIAL_REF_INVALID` | 400 | Invalid credential reference format |
| `CREDENTIAL_REF_NOT_FOUND` | 404 | Credential reference not found during task creation |
| `CREDENTIAL_KIND_MISMATCH` | 400 | Credential exists, but the `kind` is not suitable for the current operation |
| `CREDENTIAL_PROVIDER_MISMATCH` | 400 | OCR credential provider does not match the expected `ocr.provider` value |
| `CREDENTIAL_IN_USE` | 409 | Credential is referenced by tasks; `force=true` is required for deletion |
| `CREDENTIAL_REVISION_CONFLICT` | 409 | Credential has been modified since it was read |
| `CREDENTIAL_VAULT_REVISION_CONFLICT` | 409 | Vault-level `expected_revision` is outdated (older client format) |
| `CREDENTIAL_VAULT_UNAVAILABLE` | 500 | Unable to securely read and validate the credential vault |

- The three `409` errors include a lowercase `error.details.reason` (`credential_in_use`, `credential_revision_conflict`, `credential_vault_revision_conflict`, added on 2026-10-22), see [Authentication and Errors · Reasons for 409 errors for credentials](../00-Conventions/02-Authentication%20and%20Errors.md#凭据的-409-原因). The `details` field is empty for other credential errors.
- The top-level `code` and `message` fields are for compatibility. New clients should use `error.code`:

```json
{ "code": "CREDENTIAL_REF_NOT_FOUND", "message": "credential reference not found",
  "error": { "code": "CREDENTIAL_REF_NOT_FOUND", "http_status": 404, "details": {} } }
```

- The credential management API may also return generic `BAD_REQUEST` or `NOT_FOUND` errors (e.g., trying to read, update, or delete a non-existent credential returns a generic `404`).
- Invalid fields in the request body, path, or query string (for lists and deletions) result in a `400` error with a fixed, generic error message that does not reveal implementation details. If the route is hit but the HTTP method is incorrect, authentication is performed first, and then a `405` error is returned.
- Secrets, encoded values, credential vault paths, or stored records are not included in error messages.