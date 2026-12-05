> English translation of [docs/ops/planning/ai-data-access/20261125-retainpdf-mcp.md](../../../../../../docs/ops/planning/ai-data-access/20261125-retainpdf-mcp.md). The Chinese original is authoritative.

# `retainpdf mcp` (Step 3, Part 3)

> Date: 2026-11-25
> Branch: `feat/retainpdf-mcp`
> Reason: This is the last task of Step 3 in "[How can the AI access the book data?](20261124-How%20AI%20Accesses%20Book%20Data.md)". The previous two tasks were:
> "Compare the new translation with the old translation" (PR #200) and "AI-specific key" (PR #202).  Details are in the two files in this directory, dated the same day.

## Implementation

- Command-line subcommand `retainpdf mcp` (`backend/cli/src/cmd/mcp.rs`): Uses standard input and output, with each line being a JSON-RPC 2.0 request. Only implements the necessary methods:
  `initialize`, `ping`, `tools/list`, `tools/call`.  No responses to notifications; returns `-32601` for other methods, `-32700` for invalid JSON, and `-32602` for unknown tools.
  Avoids including the MCP SDK because the protocol only defines these methods, and implementing them directly is simpler than adding another dependency. The command-line interface is synchronous (`reqwest::blocking`) and does not require an asynchronous runtime.
- Two tools (parameters and behavior described in the "MCP Service" section of the [command-line documentation](../../../core/cli/README.md)):
  - `revise_translation`: The `source` parameter is hardcoded to `agent`. `expected_old_text` is required (following the "read-then-write" approach). The backend will return a rejection if the reason for rejection can be handled by the agent.  If the translation is modified, the current translation is returned; otherwise, a list of issues is returned.
  - `view_page`: For the original page, the URL is `/documents/{id}/files/pages/{page}.jpg` (the book's page number, `page=` in the anchor). For the translated page, the URL is `/jobs/{job}/files/pages/{page}.jpg` (the task's page number, `pNNN` in the anchor block). The `width` parameter is capped at 1600 (the interface itself allows up to 2400), with a default value of 1000, which is sufficient to display formulas and tables without resulting in images that are hundreds of kilobytes in size.
- Before sending a request, the command checks the characters in the ID parameter (letters, numbers, `-_:.`). Requests are not sent if the ID is invalid.
- Key: `RETAINPDF_AGENT_KEY` is prioritized. If not available, the local key from `backend.json` is used (as the external Claude Code already has permissions for the entire machine, as described in the related changes from the same day).
- The backend can be unavailable, but it can still perform handshakes and list tools. The backend is contacted again each time a tool is called.

## Testing

The `mcp_tests.rs` file uses a mock backend to test: handshakes and version negotiation, notification handling (no response), tool listing, and error codes. It also tests the request body sent for `revise_translation` (including `source: agent` and the old translation), success and validation messages, whether a translation has been modified, and whether validation has been performed.  It also verifies that requests are not sent for invalid parameters. The tests cover the URLs and returned images for both types of pages, and the behavior when the backend is unavailable.

End-to-end testing with the real backend: This branch is based on `origin/main`.  At that time, the AI-specific key and the old translation comparison features (#200 and #202) had not yet been merged. After merging these changes, the tests will be re-run (using a temporary data directory and the AI-specific key to test `view_page` and `revise_translation`).

## Not Implemented

- The `view_page` functionality shares page image generation resources with the reader. It is unknown whether the AI repeatedly accessing dozens of pages might overload the reader. This aspect ("not yet decided" in the plan) will be addressed in Step 4, when the desktop AI panel is connected and used in a real-world scenario, at which point we can measure its impact.
- Step 4: Desktop AI Panel (frontend session): The ACP client starts the agent, sends `retainpdf mcp` via `session/new`, generates and sends the AI-specific key, and prompts for confirmation before revising the translation.