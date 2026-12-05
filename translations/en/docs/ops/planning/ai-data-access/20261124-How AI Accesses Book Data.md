> English translation of [docs/ops/planning/ai-data-access/20261124-AI怎么拿到书的数据.md](../../../../../../docs/ops/planning/ai-data-access/20261124-AI怎么拿到书的数据.md). The Chinese original is authoritative.

# How AI Accesses Book Data

2026-11-24. The RetainPDF AI (11-03) is temporarily removed (the old code is in `backend/ai` at commit `56f396dc3^`) and will be added back later.
The previous implementation had its own complex scheduling and transmission system, which users found overwhelming. The goal of this implementation is **simplicity in data transmission**; the AI should be able to search for other PDFs in the library; and use the same infrastructure for both our own AI panel and external AIs (Claude Code, Codex, Gemini CLI, etc.). Knowledge base organization will be postponed.

The solution involves three agents (file-priority, tool-priority, and implementation-focused), each contributing a draft, with two rounds of feedback, followed by user-driven resolution of disagreements.

## Access Method: ACP + Read-Only Book Folder + Limited MCP Tools

- On the AI side, use the [Agent Client Protocol (ACP)](https://agentclientprotocol.com/): The client runs the agent as a subprocess, using JSON-RPC over stdio for communication.
  `session/update` streams answers, `session/request_permission` prompts the user for confirmation, and `session/new` allows the agent to access MCP services.
- Reading and searching rely on files. For tasks that files cannot handle (e.g., correcting translations, viewing entire pages), use MCP tools.

## Book Folder Structure

```
<data_root>/books/
  library.md                 Catalog of all books: title, author, tags, collections, and whether it has been recognized/translated (unrecognized books are listed with an explanation of why the full text is not available).
  <Book Title>-<Short ID>/
    meta.json                Book ID, page count, version of recognition used, translation version, source fingerprint, generation timestamp.
    toc.md                   Chapter titles → page number → file and line number.
    text/03-Chapter 3.md      Chapters are split into separate files, each under 200KB; original text and translated text are placed together.
    images/                  Screenshots of figures, formulas, and tables; full-page scans and complex tables are pre-cropped.
    source.pdf               Link to the original PDF (if a link cannot be created in Windows, the path is written in meta.json).
```

- Content is generated from `reader/regions` (original text, translated text, page number, `sub_type`), headers and footers are not exported, and only the original text is displayed for untranslated pages.
- **Anchors:** `<!-- p012-b0034 job=<ID of the actual task for this page> -->`. Page numbers use the page number of the corresponding task (same rules as the full-text index `blocks_fts`).
  Virtual tasks for merged reading (`merged-…`) have modified page numbers and are read-only, so you cannot only write "book ID + item_id". Do not write the generation number (which is shared across the entire task), as writing it into the anchor will require rewriting the entire chapter.
- **Citations** are in the format "book ID + task + item_id + a short excerpt of the original text". When re-recognized, the block number may change, so the original text is used to find it.
- Location: `data_root/books`, derived from the database, **not synchronized or backed up**, and generated independently on each device (the selected translation version is inherently specific to the local machine; see [Multi-Device Synchronization](../../../api/09-Sync/01-Multi-Device%20Sync.md)).

### When to Rewrite

- Only one process writes to the database, adding a record indicating that a book needs to be updated. A background task on the backend consumes these records to write to a temporary directory and then rename the directory. `library.md` is merged approximately every few seconds.
- Information to be recorded includes: task completion, task deletion (two places in the full-text index); **translation corrections, translation version switching, and changes synced from other devices** (the full-text index currently misses these three).
- Reconciliation: On startup and after database recovery, compare each book based on the source fingerprint in `meta.json` (the `reader_regions` already have fingerprints) to identify discrepancies and rewrite if necessary.
- **The full-text index is rebuilt together, using the user's selected translation version.** Currently, it is rebuilt only when a task is completed or deleted, and it takes the latest task for each page without considering the selected version. This is a current issue that needs to be fixed.

## MCP Tools: `retainpdf mcp`

This is a command-line subcommand that uses stdio, runs as a subprocess of the agent, does not open ports (making it inaccessible on the local network), and provides two tools:

| Tool | Parameters | Description |
|---|---|---|
| `revise_translation` | `document_id`, `item_id`, `job` (from the anchor), `new_text`, `expected_old_text`, `reason` | Finds the original task for that section, `PATCH`es the translation, and sets `source: "agent"`. Immediately returns success, validation failure (422), or conflict (409). |
| `view_page` | `document_id`, `page`, `side` (original/translated), `width` (upper limit) | Retrieves a preview image of the page and returns it. Used by agents that cannot read PDFs, and also avoids sending the entire PDF to the cloud. |

- **Translation corrections always require user confirmation:** The ACP sends a `session/request_permission` for each tool call, and a popup appears on the panel. There is a risk of malicious code injection in the main text, so automatic approval is not allowed. Use the revision history to revert changes if necessary.
- A `expected_translated_text` is added to the `PATCH` request, allowing the server to compare the old translation and prevent race conditions between "read then write".
- `search_library` is not implemented: Use `grep` and the chapter-split files locally; our own panel uses `GET /search` directly. Vector search is not implemented (yet).

## Security Prerequisites

- The API key for the desktop version is hardcoded as `retain-pdf-desktop` (`frontend/desktop/main.js`) and is also written in plain text in `~/.retainpdf/run/backend.json`.
  In single-user mode, any valid key can access all APIs (`retainpdf-accounts`'s `authorize_route` bypasses the `owner_filter`). An agent with shell access can read this key and delete books or restore backups, and a read-only book folder will not prevent this.
- The following should be implemented:
  1. **Dedicated AI Key (backend):** This key allows only reading, searching, and translation corrections with `source=agent`. Add a `agent` caller to the API registration table and only allow interfaces marked with this key.
     `retainpdf mcp` retrieves this key from environment variables.
  2. **Generate a random main key on each installation** and do not store it in a location that an agent can read (e.g., `frontend/desktop/`). The frontend session will handle this.
  3. Our own panel should, by default, reject requests from agents to run commands or write files.
- **Simultaneous Fix:** On the desktop version, the user running the shell agent and the user interacting with the GUI are the same user. The main key, even if randomly generated, must be written to `backend.json` for use by the command line, and it can be seen from the process environment variables even if not written to a file. The dedicated AI key is the same. Therefore, on the desktop, 1 and 2 are just an additional layer of protection, and the real protection is 3 (the panel does not allow shell access) and the limitation of agents to only use the `retainpdf mcp` tool. External AIs like Claude Code may have user-wide permissions, which we cannot control. Therefore, step 1 should be implemented in the web version with the dedicated AI key and a separate schedule for the random main key.

## Our Own AI Panel

- The desktop main process (Cordis plugin) acts as an ACP client, runs the agent as a subprocess, sets the working directory to `books/`, and passes `retainpdf mcp` in the `session/new` call.
- Communication between the interface and the main process uses IPC (preload has existing calls + push channels), **not HTTP**: Sharing on the local network will forward `/api` to other devices on the network.
- Uses a frontend session.

## Implementation Order

1. ~~Security Prerequisites~~ (simultaneous fix, see above: incorporate into step 3).
2. Export Book Folder: First, implement manual export (API + `retainpdf books export`). Once implemented, you can use Claude Code to open the folder for cross-book searching and reading. Then, implement the "needs update" flag, startup reconciliation, and full-text index rebuilding based on the selected version.
3. `retainpdf mcp`: `revise_translation`, `view_page`; add `expected_translated_text` to `PATCH`; dedicated AI key.
4. Desktop AI Panel (frontend session).
5. Web Version: To be determined later. Discussions favor running the AI on the user's computer, using a personal token to remotely access the server, and not running the AI on the server. Do not implement download packages (as downloading would prevent updates).

## Open Issues

- The knowledge base (where the AI writes the organized results as `wiki/`) will be postponed. We need to define the relationship between the knowledge base and the "main table" of the book library in terms of notes.
- The page image generation and the reader should share the generation quota. Will the AI generating dozens of pages clog the reader? Measure the time taken for `view_page`.