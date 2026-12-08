> English translation of [docs/core/cli/README.md](../../../../../docs/core/cli/README.md). The Chinese original is authoritative.

# `retainpdf` Command-Line Interface

Code: `backend/cli` (command), `backend/packages/retainpdf-config` (configuration).

## Configuration: `~/.retainpdf/`

Similar to Codex and Claude Code, the configuration is located in the user directory and shared between the command-line and desktop versions (`RETAINPDF_HOME` can be changed).

```text
~/.retainpdf/
  config.toml        Settings, can be edited manually; preserves comments when the program modifies values.
  credentials.toml   API keys and OCR tokens (plain text, permissions 0600).
  run/backend.json   Currently running backend: address, local access key, data directory (written when the backend starts).
```

```toml
[translation]
provider = "deepseek"        # deepseek / qwen / openai / anthropic / zhipu / custom

[providers.deepseek]         # One table for each provider (uses default values if not specified).
model = "deepseek-flash"
workers = 50                 # Concurrency
thinking = "auto"            # Thinking depth: auto / off / low / medium / high / max

[providers.custom]
base_url = "https://llm.example.com/v1"
protocol = "openai"          # API protocol: openai (/chat/completions) / anthropic (/messages)
model = "my-model"

[translation.reviewer]       # Model used for review (fine-tuning); uses the translation model if not specified.
provider = "anthropic"
thinking = "high"            # Can be the same provider as the translation model, but with a different thinking depth.

[ocr]
provider = "paddle"          # mineru / paddle / glm_ocr: List of backend OCR providers that require tokens.

[assistant]                  # AI assistant for reading pages; uses the same settings as translation if not specified.
provider = "qwen"

[backend]
data_dir = "~/RetainPDF"     # If not specified, uses the default location for the desktop version.
max_running_jobs = 2
```

```toml
# credentials.toml
[providers.deepseek]
api_key = "sk-..."
[ocr]
paddle_token = "..."         # One key for each provider: <provider>_token, e.g., mineru_token, glm_ocr_token.
```

Precedence: command-line arguments > environment variables > file > default. Environment variables can be found in `retainpdf config keys`.
(e.g., `RETAINPDF_TRANSLATION_API_KEY`, `RETAINPDF_TRANSLATION_WORKERS`, `RETAINPDF_TRANSLATION_PROTOCOL`,
`RETAINPDF_TRANSLATION_THINKING`, `RETAINPDF_DATA_DIR`). Anthropic uses the anthropic protocol by default; other providers default to openai.
`retainpdf config show` lists the effective values and their sources for each item, showing only the last four digits of the keys.

The available configuration options, validation methods, and the file in which they are stored are determined by the `retainpdf-config` configuration table (`keys.rs`).

## Commands

```text
retainpdf translate <PDF> [--pages 1-20] [--model …] [--ocr …] [--engine legacy|agent] [--tables] [--no-render]
                    [--wait] [--timeout seconds] [--out <directory>] [--format pdf|bilingual|docx|md|zip]... [--no-watermark] [--idempotency-key key]
                                    Uploads and creates a translation job from the configuration; by default returns the job ID once submitted, --wait waits until it finishes, --out downloads when finished (backend must be running).
retainpdf jobs list [--status …] [-q …] [--limit N] | show|wait|cancel|resume|failure|approve <job> | download <job> [--format …] [--out …]
                                    Lists jobs, shows progress, waits for completion, cancels, resumes (alias retry), shows the failure reason, approves held jobs submitted by AI, downloads results (backend must be running).
retainpdf serve [--detach] [--port 41000] [--host 127.0.0.1] [--backend-root <directory>] | serve status|stop [--force]|logs [-f] [-n N]
                                    Starts the backend without the desktop version: runs in the foreground (Ctrl-C stops it), or --detach moves it to the background (log in <data directory>/logs/serve.log).
retainpdf setup                     Interactive configuration of the translation provider, model, concurrency, API key, and OCR; checks the backend if it's running.
retainpdf config show|get|set|unset|keys|path|edit
retainpdf status                    Overview of the backend, data directory, library, synchronization, and backup.
retainpdf doctor                    Performs a series of checks (exits with code 2 if any checks fail).
retainpdf backup list|create|restore <number or index> [--yes] | delete <…>
retainpdf compact [--drop-events <job number>]... [--yes]
                                    Organizes the library database (only used when the backend is not running): backs up, truncates old task outputs, removes completed task event progress, compacts the database, and switches to incremental compression.
retainpdf sync status|run|on|off|test
retainpdf sync set --folder <folder> | --webdav <address> --user <username> [--password-stdin] [--device-name <name>]
retainpdf books list [-q …] [--status unread|reading|done] [--limit N] [--offset N] | show <book> | search <term> [--document <book>]
retainpdf books rename <book> <title> | mark <book> unread|reading|done | tag <book> [tag name]...
                                    Library: list books, show one, full-text search, rename, reading status, tags (by name, missing ones are created; giving no names removes all) (backend must be running).
retainpdf notes list <book> | add <book> <text|-> --page N [--pane source|translated] [--item block ID] [--quote quotation]
                    | edit <book> <note> <text|-> | rm <book> <note>
                                    Reading-page notes: list, add, edit, delete (to the recycle bin); text given as - is read from standard input (backend must be running).
retainpdf books export [--document <book number>]...
                                    Exports the library to a Markdown folder for AI reading (<data directory>/books/); only works when the backend is running.
                                    See format in docs/api/13-书库/05-书文件夹.md.
retainpdf mcp                       MCP service for AI agents (stdio, launched as a subprocess by the agent); see the "MCP Service" section below.
retainpdf agent key path|rotate     Where the AI-only key is (does not print the key), replace it (the old one is revoked immediately); see "For AI: `--agent`" below.
```

Global parameters: `--json` (outputs JSON to a script), `--data <directory>` (data directory, defaults to the configuration file, running backend, and default location for the desktop version), `--agent` (for AI, see below).

For development use only, not listed in help: `retainpdf db-snapshot dump --db <database copy> --out <file>` and `retainpdf db-snapshot diff <before> <after> [--ignore …]`,
used to compare the output of database schema changes. See [Database Contribution Guide](../contributing/database.md).

## Submitting translations, managing jobs and the library: `retainpdf translate`, `jobs`, `books`, `notes`

Since 2026-11-30 (step 1 of the plan [Command line and API for AI](../../ops/planning/ai-data-access/20261130-Command-line%20and%20endpoint%20for%20AI%20applications.md)).
Everything goes through the backend (`POST /uploads`, `POST /documents/{书}/translate`, `/jobs/{job_id}/…`); if the backend is not running it reports 「后端没开」 ("backend is not running").

- **How the request is built**: `job_request::translate_request` in `retainpdf-config`, from the effective configuration in `~/.retainpdf/` (when `upload_id` is empty, `source` is omitted):
  - Translation: the provider's model, address, protocol, thinking depth, concurrency, batch size; the API key inline (the backend accepts it and imports it into the credential store);
  - OCR: the provider, token inline; GLM-OCR puts it in `ocr.options.credential`;
  - `--pages` writes both `ocr.page_ranges` (`1-5,8`) and `translation.page_ranges` (`[1,2,3,4,5,8]`).
  - A missing translation key, or a missing token for an OCR that needs one, is reported before uploading, with how to configure it.
- **Submitted via the book's entry point**: after uploading it goes through `POST /documents/{书}/translate` (not `POST /jobs`), and the request carries no `source` (the original comes from the book's own upload).
  Uploading the same PDF again keeps the book ID, so "same book, same parameters" requests are identical; pages of this book that were already recognized also reuse OCR.
  When pages mixing reused OCR are split into several jobs, `--json` gains a `sibling_job_ids`, and `--wait` waits only for the first.
- **Duplicate-submission protection**: `--idempotency-key <key>` (also on `jobs resume`) goes into the `Idempotency-Key` request header, the mechanism the backend has had since 2026-11-24
  ([Duplicate submission protection](../../api/00-Conventions/06-Idempotency.md)): within 24 hours, the same key with the same request returns the first result without creating a new job; a different request gets 409
  `idempotency_key_reused`, one still being processed gets 409 `idempotency_key_in_flight`. When AI retries the same thing it uses the same key; for a different thing, a different key.
  (The "add `Idempotency-Key` to `POST /jobs`" written in step 1 of the plan already existed in the backend; this step only makes the command line send it.)
- **Non-blocking**: `translate` returns once submitted by default; it waits only with `--wait` (or when `--out` is given).
  - `jobs wait` polls `GET /jobs/{job_id}` every 3 seconds and writes progress lines to stderr.
  - If `--timeout` is reached before it finishes, exit code 3; the job keeps running.
- **Exit codes**: 0 success; 1 error (a failed or cancelled job is also 1); 2 checks failed (`doctor`); 3 timed out before finishing; 4 a job submitted by AI exceeded the page quota and is held waiting for user approval (2026-12-02).
- **`--json`**:
  - `jobs list`, `show`, `cancel`, `resume`, `failure` output the backend endpoint's `data` unchanged (contracts `job-status.v1`, `job-actions.v1`, `job-reports.v1`);
  - `translate` outputs `{job_id, document_id, upload_id, page_count, status}`, plus `finished` and `job` (job details) if it waited, plus `files` if it downloaded;
  - `jobs wait` outputs `{finished, job}`;
  - `jobs download` outputs `{job_id, files: [{format, path, bytes}]}`.
  - On error, stderr gets one line `{ok: false, error, http_status?, code?, reason?}`; `code` and `reason` are the backend's `error.code` and `error.details.reason`.
  - The separate contract `cli-output.v1` written in the plan was not made: the output is the backend's contract, and the extra wrapping layers are described here.
- **Library, notes** (`books list|show|search|rename|mark|tag`, `notes …`): via `/documents`, `/search`, `/tags`, `/documents/{书}/notes`;
  `--json` likewise is the backend's `data` unchanged (contracts `library-documents.v1`, `reader-notes.v1`). Deleting books is not in the command line (`DELETE /documents/{id}` permanently deletes along with jobs;
  do it in the desktop version).
- **Changing settings**: use the existing `retainpdf config set` (writes `~/.retainpdf/` directly; the desktop version gets the new values the next time it reads settings); no separate `settings` command.
- **Download**: file names `<job ID>-<name>` (`translated.pdf`, `side-by-side.pdf`, `translated.docx`, `ocr.md`, `all.zip`), written to `.part` first and then renamed.
  `--no-watermark` adds `?watermark=0` for PDF and Word.

## For AI: `--agent`, `retainpdf agent key`

Since 2026-12-01 (first half of step 3 of the plan).

- **Where the key comes from**: on first startup the backend (single-machine mode) generates an AI-only key, stored in `<data directory>/auth/agent-key` (directory 0700, file 0600);
  it does not go into `~/.retainpdf/credentials.toml` or into the agent's configuration files. The backend's environment variable `RUST_API_AGENT_KEYS` is still accepted as before.
- **`--agent`**: the command line calls the backend with this key (with the environment variable `RETAINPDF_AGENT_KEY` when it has a value).
  - It can only call endpoints the backend registers for AI (those whose "who uses it" in the [endpoint index](../../api/00-API%20Index.md) lists `agent`); others return 403 `agent_key_not_allowed`;
  - When the backend is not running it does not modify the data directory directly (`backup`, `compact`, `sync` and others that operate on the database directly are all refused); it reports 「后端没开」 ("backend is not running") and tells the user to open RetainPDF or run `retainpdf serve --detach`;
  - Backend running but no key file yet (the backend is an old version): calls to the backend report 「还没有 AI 专用密钥」 ("no AI-only key yet"); restarting the backend once creates it.
- **What is currently open to AI**: job list, details, cancel, failure reason, downloading results; upload; library book list, viewing books, search, renaming and reading status, tags; reading, writing and deleting notes (deleting moves to the recycle bin);
  the previously existing book reading, page images, revising translations, control tree, memory; submitting translations and resuming (since 2026-12-02, with a page quota, see below). Deleting jobs, deleting books, restoring backups, sync, admin endpoints and approving held jobs are not given.
- **Page quota** (2026-12-02, [Jobs submitted by AI](../../api/06-Stage%20Operations/04-AI%20Job%20Holds%20and%20Approval.md)): translations and resumes submitted with `--agent` are counted by pages;
  `agent.job_max_pages` (per job, default 100) and `agent.daily_pages` (daily total, default 200) are in `~/.retainpdf/config.toml`, changed with `retainpdf config set agent.daily_pages 300`; 0 means unlimited.
  Over the quota, the job is still created but held and not started: `translate` (does not wait even with `--wait`), `jobs resume`, `jobs wait` exit with code **4**, and `--json` gains a `hold`;
  `jobs show` and `jobs list` show 「挂起」 ("held") and how to approve. The user approves starting it with `retainpdf jobs approve <job>` (refused with `--agent`); to decline, `jobs cancel`.
- **`retainpdf agent key path`**: where the key file is and whether it exists (`--json` is `{path, exists}`); does not print the key.
- **`retainpdf agent key rotate`**: replaces the key; the old one is revoked immediately. Each time the backend checks a key it glances at whether the file (modification time, length, inode) changed, and rereads it if so, without a restart;
  if the file is deleted the key is gone, and is generated again at the next startup. An ongoing reading-page question conversation holds the old key; just start a new one. Refused with `--agent` (the user has to rotate it themselves).
- **Not a security boundary**: an AI that can run a shell is the same system user as the user and can read the local master key (`run/backend.json`). This key is for accounting and narrowing down well-behaved AI.

## Starting the backend without the desktop version: `retainpdf serve`

Since 2026-11-30 (step 2 of the plan [Command line and API for AI](../../ops/planning/ai-data-access/20261130-Command-line%20and%20endpoint%20for%20AI%20applications.md)).

- **Layout detection** (`backend/cli/src/launch.rs`):
  - **Installer package**: the command line is in the desktop version's `Resources/backend/bin/retainpdf` (the one linked by "Settings → Update → Install Command-Line Tools"), next to `rust_api`, `retain-jobsd`,
    `retainpdf-pipeline`; one level up are the bundled Python, Typst, fonts and pipeline scripts; Node is the desktop version's own Electron (`Contents/MacOS/RetainPDF`).
  - **Source checkout**: the command line is in `target/<debug|release>/`, Python is `backend/.venv` (`UV_PROJECT_ENVIRONMENT` can point elsewhere); first run
    `cargo build -p retainpdf-api -p retainpdf-runnerd`.
  - `--backend-root` specifies it directly (the installer's `Resources/backend` or the source's `backend/`).
- **Environment variables** are assembled following the desktop version's `frontend/desktop/src/main/backend-env.js` (installer) and `ops/development/dev_stack.py` (source); when changing one, change the other to match;
  the concurrent job count, sync interval and backup interval in `[backend]` serve as defaults (values already given in the environment are not overridden), same as the desktop version. Jobs run in-process (same as the desktop version; no separate jobsd).
- **Key and ports**: uses the desktop version's local key `retain-pdf-desktop` and ports 41000 / 42000 / 41002 (if `--port` changes it, the other two follow at +1000 / +2).
  Listens only locally by default; when `--host` gives another address, provide your own key via the environment variable `RUST_API_KEYS` (at least 16 characters).
- **One backend per data directory**: if a backend is already running (recorded in `run/backend.json`, `/health` responds) it is reported and no second one is started; an occupied port (most likely the desktop version is open) is also reported.
- **`--detach`**: its own process group (closing the terminal doesn't take it down), log appended to `<data directory>/logs/serve.log`; returns once the backend has written its runtime record and `/health` responds
  (at most 180 seconds; if it exits without coming up, the last 30 lines of the log are printed). `--json` outputs `{pid, api_base, data_dir, log, layout}`.
- **`serve stop`**: does not stop while jobs are queued or running, unless `--force`; sends SIGTERM (`taskkill /T` on Windows), waits at most 90 seconds, and with `--force` kills it hard if still running at the timeout.
- **`serve status`**: exit code 0 if running, 3 if not.
- Differs from the plan: the plan described a separate `retainpdf-launch` package; it lives in the command line for now (`launch.rs`), to be revisited when the desktop version needs to call it directly.

### Desktop version attaching to a backend started by `serve` (handed to the frontend)

The desktop version currently reuses an already running backend only during development (or with `RETAINPDF_DESKTOP_ALLOW_EXTERNAL_BACKEND=1` set) (`canReuseExistingBackend` in `frontend/desktop/src/main/plugins/backend.js`);
the packaged version, finding 41000 occupied, switches ports and starts another one, so the same data directory gets two backends writing. To achieve "the desktop version attaches directly to a backend started by `serve`;
quitting from the tray only closes the UI, while the backend and jobs keep running", the frontend changes:

- The packaged version also reuses: if the backend process recorded in `~/.retainpdf/run/backend.json` is alive, its data directory is the same as the one the desktop version wants, `/health` responds, and `GET /jobs` with `retain-pdf-desktop` succeeds,
  use it directly (port from the record's `api_base`) instead of starting another;
- Such an "attached" backend is not stopped when the desktop version quits (`backend.js` already stops only the child process it started itself).

## MCP Service: `retainpdf mcp`

Starting 2026-11-25. MCP service for AI agents (Claude Code, Codex, Gemini CLI, or future AI panels in the desktop version).
stdio, each line is a JSON-RPC 2.0 message, no port; protocol version 2025-06-18 (clients should follow 2025-03-26 and 2024-11-05 versions).
See [How AI Can Access Book Data](../../ops/planning/ai-data-access/20261124-How%20AI%20Accesses%20Book%20Data.md).

The content of the books is accessed by the agent directly from the book folder (`<data directory>/books/` exported by `retainpdf books export`). Here are two tools (the two interactive blocks in the reading page question, see below):

| Tool | Parameters | Description |
|---|---|---|
| `revise_translation` | `job_id`, `item_id` (copied anchor), `new_text`, `expected_old_text` (the translated sentence), `reason` | `PATCH /jobs/{job_id}/translations/{item_id}`, `source: "agent"`, includes `expected_translated_text`.  If modified, fails the check, or the task is running, the result includes the reason and the current translation/problem list. |
| `view_page` | `side`: `source` for `document_id` + page number `page`; `translated` for `job_id` + anchor `item_id` (using `pNNN` for page number) or task's page number `page`; `width` 240～1600, default 1000 | Returns the page image (JPEG). |

- **Key:** The AI-only key: the environment variable `RETAINPDF_AGENT_KEY` (passed by the bridge for reading-page questions) takes precedence; otherwise it reads `<data directory>/auth/agent-key` (issued by the backend itself, 2026-12-01);
  only when neither exists (the backend is still an old version) does it use the local key from `run/backend.json`. When using the AI dedicated key, only the interfaces listed in the registration table with `agent` are accessible; translation changes can only be recorded as `agent`.
- **Backend Not Running:**  The service starts and lists the tools, but calls to the tools will return "RetainPDF is not running." The backend is re-checked each time a tool is called, so the service can be used even if RetainPDF is started in the meantime.
- Translation changes require user confirmation: The annotation for the tool in the MCP indicates that it is not read-only. Claude Code prompts the user each time. The desktop AI panel displays a confirmation dialog (step 4).
- To connect: `claude mcp add retainpdf -- retainpdf mcp`, then open Claude Code in the book folder.
- **Two additional tools for reading page questions (2026-11-26):** The ACP bridge adds a MCP in `env` for `RETAIN_OPENUI_PROMPT`,
  `RETAIN_OPENUI_LIBRARY`, `RETAIN_OPENUI_CHECK`, `RETAIN_OPENUI_NODE` in the `session/new` call; when present, appends the L0 interactive block to the `instructions`, adds two tools: `openui_spec` (for description) and `openui_check` (to run a checker), without calling the backend. The `retainpdf mcp` command configured in the terminal does not have these variables and has the same two tools.
  See [Reading Page Questions](../../api/16-AI/01-Ask%20Questions%20on%20the%20Reading%20Page.md) for the "interactive blocks in the answer."

## Backend Running or Not

Only one program can write to the same data directory at the same time. The command-line first checks `run/backend.json`: if the process is running, the data directory is the same, and
`/health` responds, then commands that modify data (backup, restore, sync) are passed to the backend (`books export` can only be done through the backend, which will error if the backend is not running; `compact` is not passed, and the backend will refuse if it is running: database compression requires exclusive access to the database). If no backend is using the data directory, the data directory is directly
accessed (following the same rules as the backend: backup before restoring, do not restore if a task is running; sync uses `retainpdf_data::sync::control`,
which is the same as the backend). If the record says the backend is running but cannot be connected, the commands that modify data will be rejected. `status` and `doctor` are read-only and can be used at any time.

The backend only writes a running record when `RUST_API_WRITE_RUNTIME_FILE=1` (desktop version, development scripts). Test and other deployments do not touch the user directory.

## Desktop Version

- **The only source of configuration is `~/.retainpdf/`.** The settings for the translation provider, each provider's model/address/concurrency/API key,
  and OCR tokens are read and written by the command line (`retainpdf config export --with-secrets` / `config import`, see
  `frontend/desktop/src/main/retainpdf-home.js`). Changes made in the terminal are reflected in the next application startup.
- **`desktop-config.json` only stores UI state and other task options** (first launch, tray notification, formula mode, etc.) and does not store keys.
- **Automatic migration on the first launch of a new version.** Settings from the old file are moved to `~/.retainpdf/`, and the old file is first backed up as
  `desktop-config.before-retainpdf-home.json` (permissions 0600), and these fields are then removed from the old file.
- **When starting the backend:**
  - `[backend]` (concurrent tasks, sync interval, backup interval) and `[assistant]` (model, address, key, number of tools) are passed as default values
    for environment variables;
  - If `backend.data_dir` is specified, it is used as the data directory;
  - `RUST_API_WRITE_RUNTIME_FILE` is enabled.
- **If the command line is not compiled, the old behavior is restored** (everything is in `desktop-config.json`), which does not affect development.
- **Settings → Update → "Install Command-Line Tools":**
  - Links the `retainpdf` package to `/usr/local/bin` (if writable) or `~/.local/bin`; prompts the user if the latter is not in the PATH.
  - Overwrites existing files with the same name.
  - Not supported on Windows.

The AI assistant service for reading pages was removed along with RetainPDF's own AI (only Studio's AI remains) on 2026-11-03;
the `[assistant]` section can still be read and written, and exported, but it is no longer used by the backend.