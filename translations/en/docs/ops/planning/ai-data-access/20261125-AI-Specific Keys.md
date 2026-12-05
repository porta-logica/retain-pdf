> English translation of [docs/ops/planning/ai-data-access/20261125-AI专用密钥.md](../../../../../../docs/ops/planning/ai-data-access/20261125-AI专用密钥.md). The Chinese original is authoritative.

# AI-Specific Key (Step 2 of 3)

> Date: 2026-11-25
> Branch: `feat/agent-key`
> Reason: Step 3 of "[How can the AI access the book data?](20261124-How%20AI%20Accesses%20Book%20Data.md)".  The "Simultaneous Correction" section regarding security prerequisites is finalized: the AI-specific key is just an extra layer on the desktop version.  The truly useful part will be the personal token for the web version in the future.  We'll implement it first, and `retainpdf mcp` will use it.

## Implementation

- **Configuration:** `RUST_API_AGENT_KEYS`, comma-separated.  This can be left unset; the value will only be read from the environment variable (not from `auth.local.json`).  The application will refuse to start if the AI-specific key is the same as the main key.  When not using a loopback connection, the AI-specific key must be at least 16 characters long, and the development default value cannot be used.
- **Authentication** (`api/src/auth.rs`):  The authentication process first checks for the AI-specific key, and then the main key. If the AI-specific key is present, it grants access with `Principal::agent()` (`AuthVia::AgentKey`).  The data is based on the local user, and the role is assigned to a regular user (so that even if there's a leak, access is limited and cannot reach interfaces intended only for administrators).
- **Access Control** (`enforce_access`, used in both single-user and multi-user modes): The AI-specific key only allows access to methods and addresses listed in the interface registration table with `by(…)` indicating `agent` (`app::endpoints::agent_allowed`).  All other requests result in a 403 error (`agent_key_not_allowed`).  Non-existent addresses still return a 404 error.  A new error code, `AppError::forbidden_because`, has been added.
- **Translation:**  When using the AI-specific key to `PATCH` a translation, the `source` field must be set to `"agent"`; otherwise, a 403 error (`agent_source_required`) will be returned.
- The calling party for the registration table now includes a category called `agent`. This is the only category with runtime effects. The `CLAUDE.md` file and the interface directory documentation will specify this.

## 7 Features Released

| Interface | Access Granted To |
|---|---|
| `GET /documents`, `GET /documents/{id}` | Listing books, viewing a book (including source task information and page numbers) |
| `GET /search` | Full-text search |
| `GET /jobs/{job_id}/translations/{item_id}`, `PATCH` to the same address | Reading a translation, `revise_translation` |
| `GET /documents/{id}/files/pages/{page}`, `GET /jobs/{job_id}/files/pages/{page}` | Original page view, translated page view (the previous calling party was `none`) |

The `route_manifest` tests will fix this table. Adding an `agent` entry will grant access, and this should be visible in the tests.

## Not Implemented

- Generating this key on the desktop version and passing it to the backend and agent (Step 4, frontend session).
- Randomly generating the main key during each installation: This is not scheduled for now (see the "Simultaneous Correction" section in the plan).