> English translation of [docs/ops/planning/api-client-codegen/20261022-从契约生成前端请求函数.md](../../../../../../docs/ops/planning/api-client-codegen/20261022-从契约生成前端请求函数.md). The Chinese original is authoritative.

# Generating Frontend Request Functions from Contracts

**Status:** Proposed, backend agreement pending (2026-10-22, see section 6 for response)

**Date:** 2026-10-22

**Scope:** `contracts/`, `frontend/packages/api`; the backend will only provide the endpoint table within the contracts.

## 1. Why We Need to Do This

The current friction between frontend and backend is concentrated in the "request function" layer:

- There are 95 hand-written exported request functions in `frontend/packages/api/src`. The URLs, methods, query parameters, and request body field names are all manually typed. The type definitions are either hand-written or use `any` (before 2026-10-22, the collection and search results also returned `Promise<any>`).
- Whenever the backend changes an endpoint, they have to create a handover document (including the old and new code), and the frontend has to manually update the code. Missing updates are only discovered at runtime.
- Starting on 2026-10-22, the backend will return a 400 error for unrecognized query parameters and request body fields ( `fix/library-paging-and-unknown-fields`). Typos in field names, previously silently ignored, will now result in errors, making compile-time checks even more crucial.

Half of this problem has already been addressed: `contracts/*.schema.json` generates `contracts/dist/*.d.ts`, and the frontend references these types from `@retainpdf/contracts/<name>` (this part of the library was just updated on 2026-10-22). What's missing is the other half: **the request functions themselves.**

## 2. Current Foundation

- **Interface Registry:** Each interface has a corresponding entry in the `crate::endpoints!` table, and `backend/api/docs/routes.txt` is generated from this table. There are 158 interfaces in total.
- **Contract Endpoint Table:** Each of the 15 contracts has an `endpoints` array, totaling 63 entries. Each entry includes at least `method` and `path`, and most include `query`, `input`, and `output` (definition names), such as:

  ```json
  { "method": "GET", "path": "/api/v1/documents", "query": "ListDocumentsQuery", "output": "DocumentListView" }
  ```

  The 17 entries in `library-documents.v1` already cover all interfaces for books, collections, and search.
- **Generator:** `contracts/scripts/generate-types.mjs` already generates TypeScript types from the schema, and `generate:check` ensures this in the tests.
- **Runtime:** `packages/api` already includes `apiFetch`, `buildApiHeaders`, `unwrapEnvelope` (for unpacking `{code, data}`), and `attachErrorDetails` (for attaching `reason` and `error_code` to errors).

Therefore, only one step remains: to have the generator create the actual call functions based on the endpoint table, in addition to generating the types.

## 3. Proposed Solution

### 3.1 Backend: Prepare the Endpoint Table for Code Generation

For each endpoint, add the following fields (leaving existing fields unchanged):

| Field | Description |
|---|---|
| `client_name` | The name of the generated function, e.g., `listDocuments`, `patchDocument`. This should be explicitly specified, not inferred from the path, to avoid function names changing when the path changes. |
| `query` / `input` / `output` | Already existing. Leave blank if there is no request body or query parameters. |
| `transport` | The transport method: `json` (default, using the `{code, data}` envelope), `sse`, `binary`, `websocket`, or `raw_json` (without the envelope).  It should *not* be called `response`, as `jobs-control.v1` already uses the `response` key to indicate the return type. |

Additionally, add a backend test: for each `method + path` in the contract endpoint table, ensure that it exists in the interface registry. The reverse is not required; management interfaces and internal APIs do not need to be included in the contract. This prevents old, deleted endpoints from lingering in the contract. This check should be placed in the `route_manifest` test in `rust_api`, comparing directly against the registry. The rules are:

- `jobs-control.v1` is for jobsd's interfaces and should be excluded from the rust_api registry (or a separate test for jobsd's routes should be created).
- The `path` in `runtime-config.v1` is the address of the Python AI service, and the external address is in `proxy_path`. Compare against `proxy_path` instead.
- Path parameter syntax should be standardized (e.g., use `:job_id` instead of `{job_id}`).

The existing `response_body: "binary"` in `agent-calculation.v1` should be added to the `transport` field by the backend.

The frontend team will provide a list of interfaces that are called by the frontend but not yet included in the contract. The backend will then add these interfaces to the contract in batches (see section 5).

### 3.2 Frontend: The Generator

The generator will be placed in the frontend (`frontend/packages/api/scripts/`) and will read `contracts/*.schema.json`, outputting the generated code to `frontend/packages/api/src/generated/`. The contract package will only contain the type definitions; the generator and the check for "latest generated code" will both be managed by the frontend. For each endpoint with `transport: json`, a function will be generated:

```ts
// Generated code, do not modify
export function listDocuments(
  apiPrefix: string,
  query?: ListDocumentsQuery,
  init?: RequestOptions,
): Promise<DocumentListView> {
  return request({ apiPrefix, method: "GET", path: "documents", query, init });
}

export function patchDocument(
  apiPrefix: string,
  params: { document_id: string },
  body: PatchDocumentInput,
  init?: RequestOptions,
): Promise<DocumentRecord> {
  return request({ apiPrefix, method: "PATCH", path: `documents/${encodeURIComponent(params.document_id)}`, body, init });
}
```

- Path parameters will be extracted from placeholders like `:document_id` and will all be `encodeURIComponent`.
- `query` parameters will be encoded according to the schema: arrays will be joined with commas (e.g., `job_ids=a,b`), and `undefined` and empty strings will not be included.
- The generated code will only include the transport layer, using a small, hand-written `request()` function: this function will handle address construction, `X-API-Key` headers, envelope unpacking, and `attachErrorDetails` in case of errors. This ensures that cross-cutting concerns like multi-user mode cookies and `AbortSignal` are only written once in the `request()` function.
- Functions for `sse`, `binary`, `websocket`, and `raw_json` will not be generated in the first phase; they will continue to be written manually (specific handling is required for streaming, downloads, and terminals).

### 3.3 Frontend: Reduce the Amount of Hand-Written Code

Currently, hand-written functions in addition to making requests, also perform two tasks: converting errors to English and providing default values for return values. After generation:

- Functions that only forward requests will be removed, and the calling code will use the generated function instead.
- Functions that provide English error messages or default values will be retained as thin wrappers, calling the generated function internally.

A "ratchet test" will be added: the number of direct calls to `buildApiEndpoint(` in `packages/api/src` should only increase or stay the same (currently 55); new interfaces must use the generated functions.

## 4. Benefits

- When the backend changes an endpoint, a recompile will immediately flag the error in the frontend, eliminating the need for handover documents and manual updates.
- Field names and query parameter names will be checked at compile time, preventing the "unrecognized field 400" errors.
- Handover documents will only need to describe behavioral changes (e.g., "now returns 404"), not the calling pattern.
- The `packages/api` directory on the frontend is expected to have over half of its hand-written code removed.

## 5. Phased Approach

| Phase | Task | Responsible Party |
|---|---|---|
| 0 | Pilot with the 17 endpoints in `library-documents.v1`: backend adds `client_name` and `transport`; frontend writes the generator and `request()`, and replaces `documents.ts`, `collections.ts`, and `search.ts`. | Frontend and backend |
| 1 | Frontend creates a list of interfaces that are called but not yet in the contract; backend adds these to the contract by domain (prioritizing tasks, reading data, and AI conversations). | Frontend creates the list, backend adds the interfaces |
| 2 | Migrate the remaining domains; add the `buildApiEndpoint(` ratchet test. | Frontend |
| 3 | Evaluate whether to generate `sse`, `binary`, etc. (at least generate the address and parameter types). | To be determined |

Interfaces related to multi-user functionality (e.g., the management backend, user accounts) are frozen and will be addressed last, or not at all.

## 6. Backend Response (2026-10-22)

1. The new field name will be `client_name`, not `op`. `op` is an internal operation name for jobsd (launch / cancel / terminate) and has a different meaning. The field for the return transport method will be called `transport`, not `response` (name collision, see 3.1).
2. The consistency check between the contract and the interface registry will be placed in the `route_manifest` test in `rust_api`, according to the rules in 3.1.
3. The generated client code will be placed in `frontend/packages/api/src/generated/`, and the contract package will only contain type definitions.
4. For JSON interfaces that do not use the `{code, data}` envelope:
   - `/api/v1/internal/model/jobs/...` (internal interfaces for the model executor, called by workers, not directly by the frontend) should return raw JSON and be marked with `raw_json`.
   - `/api/v1/ai/*` are interfaces that forward requests to the Python AI service, which returns whatever it wants. These interfaces should be added to the contract and verified on a case-by-case basis (this part will be deferred for now, as users have expressed a need to postpone it).
   - For non-JSON responses: file exports (`binary`, see `backend/api/docs/file-responses.txt`), progress events (`sse`), the assistant terminal (`websocket`), and the terms table (`export.csv` - `binary`).

The backend has a backlog of fixes, including a new `ocr-providers.v1` contract. The contract changes will be applied after this backlog is merged into main.

For phase 0, the frontend will create the `client_name` for the 17 endpoints, and the backend will add them to the contract (see the list below).

| Method | Path | `client_name` |
|---|---|---|
| GET | `/api/v1/documents` | `listDocuments` |
| GET | `/api/v1/documents/:document_id` | `getDocument` |
| PATCH | `/api/v1/documents/:document_id` | `patchDocument` |
| DELETE | `/api/v1/documents/:document_id` | `deleteDocument` |
| GET | `/api/v1/documents/:document_id/reading` | `getDocumentReading` |
| GET | `/api/v1/documents/:document_id/translation-coverage` | `getTranslationCoverage` |
| GET | `/api/v1/documents/:document_id/files` | `listDocumentFiles` |
| GET | `/api/v1/documents/:document_id/metadata-suggestions` | `listMetadataSuggestions` |
| POST | `/api/v1/documents/:document_id/metadata-suggestions` | `createMetadataSuggestion` |
| POST | `/api/v1/documents/:document_id/metadata-suggestions/:suggestion_id/apply` | `applyMetadataSuggestion` |
| GET | `/api/v1/search` | `searchLibrary` |
| GET | `/api/v1/collections` | `listCollections` |
| POST | `/api/v1/collections` | `createCollection` |
| PATCH | `/api/v1/collections/:collection_id` | `patchCollection` |
| DELETE | `/api/v1/collections/:collection_id` | `deleteCollection` |
| POST | `/api/v1/collections/:collection_id/documents` | `addCollectionDocuments` |
| DELETE | `/api/v1/collections/:collection_id/documents/:document_id` | `removeCollectionDocument` |

The `transport` for all 17 endpoints will be `json`.

## 7. What We Will Not Do

- We will not be changing frameworks. `dsh` uses `typert` to generate client code from server-side decorators, but this only works if the backend is a Node service on Cordis. Our backend is written in Rust, so we will not be porting their code.
- We will not be introducing the entire OpenAPI toolchain. A few hundred lines of code for the generator are sufficient; we do not need to maintain a separate OpenAPI documentation set.