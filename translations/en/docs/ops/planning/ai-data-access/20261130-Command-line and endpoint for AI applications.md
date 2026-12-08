> English translation of [docs/ops/planning/ai-data-access/20261130-命令行和接口给AI用.md](../../../../../../docs/ops/planning/ai-data-access/20261130-命令行和接口给AI用.md). The Chinese original is authoritative.

# Command-line and Endpoint Interfaces for AI Use, Background Operation (Proposed Solution)

> Date: 2026-11-30
> Reason: User request: "Enhance CLI and API capabilities to facilitate AI control and background operation."
> The user specified several features, details of which can be found in [User Request: Command-line and Endpoint Interfaces for AI Use](20261130-User-Defined%20-%20Command-Line%20and%20Endpoint%20Interfaces%20for%20AI%20Applications.md).

## Current Situation

- **Command-line** (`backend/cli`): Currently only includes `setup`, `config`, `status`, `doctor`, `backup`, `compact`, `sync`, `books export`, and `mcp`.
There are no functionalities for translation, progress checking, result retrieval, job management, or library management. AI systems must construct HTTP requests manually.
- **AI-specific keys** are only read from the `RUST_API_AGENT_KEYS` environment variable and require user configuration. If not configured, the command-line and MCP use the local keys, making it difficult for the backend to distinguish between human and AI users.
These keys can access 17 endpoints (reading, searching for books, page images, translation, control tree, memory).
- **The backend can only be started from the desktop application or development scripts:** Environment variables (port, data directory, Python, Typst, fonts, etc.) are defined in the desktop application's `backend-env.js` file, but are not available in the command-line interface. Machines without the desktop application installed (servers, NAS devices) must use Docker.
- **Closing the window:** The application is currently minimized to the system tray, and the backend continues to run (`desktop-windows.js`). Exiting from the system tray stops the backend, along with any associated jobs.
- **Control tree** (`/ai/control/*`): Only accepts control session tokens issued by the ACP bridge. The book is determined by the session. Configurations like `retainpdf mcp` entered directly in the terminal will not work without a token and will revert to the older tools.

## Desired State

AI (Claude Code, Codex, Gemini CLI, or the AI panel within the desktop application) should be able to perform the following four types of tasks. These can be accessed through the command-line (`--json`) or MCP, with identical functionality available on both.

| Category | Functionality |
|---|---|
| Translation and Result Retrieval | Create a translation job (model, OCR, page range, engine), check progress, wait for completion, and download the translated PDF/Markdown/bilingual document. |
| Job Management | List jobs, view details, cancel jobs, retry failed stages, and view failure reasons (error codes, log summaries). |
| Library Management | List books, search for books, view a book, modify book names and tags, move to the recycle bin, and read/write notes. |
| Settings Modification | View and modify translation providers, models, concurrency, and OCR settings. Keys can only be set, not read. |

In addition, the AI should receive a confirmation upon submitting a job and not need to wait for its completion. The backend should also be able to be started without the desktop application. Finally, skills and MCP should be installable with a single command within the agent.

## Five-Step Implementation

Each step will be implemented in a separate branch and draft PR, and merged in order. Step 1 is independent and can be started first.

### Step 1: Command-line functionality for job creation, job management, and library management (endpoints already exist).

This step will only involve changes to the command-line interface, without modifying the existing backend endpoints

```text
retainpdf translate <PDF> [--pages 1-20] [--model …] [--ocr …] [--engine classic|agent] [--wait] [--out <directory>]
retainpdf jobs list [--status running] [--limit N]
retainpdf jobs show|wait|cancel|retry|failure <task>
retainpdf jobs download <task> [--pdf|--md|--bilingual] [--out <directory>]
retainpdf books list|search |show|rename|tag|trash <book>
retainpdf notes list|add|edit|rm <book> …
retainpdf settings show|set <key> <value> # Uses the backend endpoint; keys are only accepted via --stdin and are not echoed.
```

- **Upload:** The `translate` command first performs a `POST /uploads` request, followed by a `POST /jobs` request, just like the web interface.
- **Non-blocking:** By default, `translate` returns the job ID immediately after submitting the request; the `--wait` option is required to wait for completion.
- `jobs wait` polls the `progress/events` endpoint. If the `--timeout` is reached, the exit code is 3, but the job continues to run.
- **Output for AI processing:**
- The output of `--json` is formatted in a fixed structure, conforming to the `cli-output.v1` contract (specific to the command-line interface).
- Exit codes are fixed: 0 for success, 1 for error, 2 for validation failure, 3 for incomplete, and 4 for awaiting user confirmation.
- In case of an error, the JSON includes the backend's `code` (error code table is available).
- **No duplicate submissions:** The `POST /jobs` request includes an optional header `Idempotency-Key`. Submitting the same key within 24 hours will return the result of the first submission.
AI timeouts and retries will not incur additional charges. This is the only backend change, and it only adds functionality.

### Step 2: `retainpdf serve` - Run without the desktop application

```text
retainpdf serve [--detach] [--port 41000] [--data <directory>] [--host 127.0.0.1]
retainpdf serve status|stop|logs
```

- **Startup Method:** Combine environment variables, start `rust_api` (which hosts `jobsd`), and write to `~/.retainpdf/run/backend.json`.
- The environment variable configuration is copied from the desktop version's `backend-env.js` and placed in a new package called `retainpdf-launch`. It searches for executables, Python, Typst, and fonts based on the "backend root directory":
- Command-line interface in the desktop installation package: `<application>/Resources/backend`, searches upwards from the command-line's location.
- Source code checkout: `backend/`, which can also be used in the development environment.
- Both configuration methods use the same set of test cases (JSON fixtures), and the desktop version can be modified to directly call `retainpdf serve --foreground` in the future (this is a frontend issue and not required).
- **`--detach`:** Runs in the background, and logs are written to `<data directory>/logs/serve.log`.
- `stop` first waits for running tasks to complete (similar to the graceful-stop in the desktop version) before forcibly stopping with `--force`.
- **Listening Address:** Defaults to `127.0.0.1`. To listen on a different address, a non-default master key is required (according to the existing backend rules).
- **Only One Backend Per Data Directory:** `serve` first checks `run/backend.json`. If another instance is already running, it will report an error and prevent starting a second instance.
- **Relationship with the Desktop Version:** (Handled by the frontend) When the desktop version starts, if it detects a healthy backend already running in the same data directory, it will connect to it instead of starting a new one.
This means that when you "exit" from the system tray, only the interface is closed, and the backend process started by `serve`, along with the tasks, continue running. The user's statement "the task continues running after closing the window" is already partially achieved; the "exit" part relies on this behavior.
- **Servers, NAS:** Docker is still recommended. `serve` is intended for machines with the desktop version or source code installed. Creating system services (launchd / systemd) will not be implemented this time.

### Step 3: The backend generates the AI key, and AI tasks are executed based on the quota

- **Key:**
- When the backend starts for the first time, a key specifically for the AI is generated and stored in the `auth/agent-key` file within the data directory (with permissions 0600). This key is not stored in the `~/.retainpdf/credentials.toml` file or in the agent's configuration file.
- The environment variable `RUST_API_AGENT_KEYS` is still recognized.
- `retainpdf agent key rotate` can be used to generate a new key (rendering the old one invalid).
- **How the AI uses this key:**
- Global command-line parameter `--agent`: This parameter tells the AI to use this key to connect to the backend. In the skills section, ensure that every command includes the `--agent` parameter.
- `retainpdf mcp` is now configured to use this key by default (previously, it used `RETAINPDF_AGENT_KEY` or the local key).
- **Not a security boundary:** Even AI that can execute shell commands can access the local key. This layer is intended for tracking and limiting usage, as documented.
- **Released Endpoints:** The registration table `by(…)` includes `agent`:
- Uploading, creating jobs, job lists and details, progress events, downloading artifacts, canceling, retrying stages, and failure reports.
- Renaming, tagging, recycle bin, and notes for the library.
- Reading and modifying translation settings (the key is only used for writing).
- Not released: Deleting jobs, restoring backups, synchronization, multi-user functionality, and administrator endpoints.
- **Quota:** Two new items have been added to the settings, accessible from both the desktop application's settings page and the `retainpdf settings set` command:
- `agent_daily_pages`: The total number of pages submitted by the AI per day, defaulting to 200.
- `agent_job_max_pages`: The maximum number of pages allowed for a single job submitted by the AI, defaulting to 100.
- **Tracking:** The job table includes a `submitted_via` field (`web` / `cli` / `agent`), which records how the job was submitted. The number of pages submitted by the AI and the local date are used for tracking.
- **Exceeded Quota:** If the quota is exceeded, the job is still created, but its status is set to `awaiting_approval`, and it is not added to the queue. An HTTP status code of 202 is returned, along with `approval_required: true` and a reason. The command-line exit code is 4.
- **Approval:** Users can approve jobs either from the desktop application (by clicking "Approve Start" on the job card) or using the command `retainpdf jobs approve <job_id>` (without the `--agent` parameter).
- A new endpoint `POST /jobs/:job_id/actions/approve` is available, but it is not accessible to the AI key. If not approved, the job is canceled.
- **For the Frontend:** A new status value is added to the job status, and the `job-status` contract is updated accordingly. The frontend's generation type and status branches must also be updated and included in the handover documentation.

### Step 4: Expose the control tree to the agent running within the terminal, adding job and library nodes.

- **The control tree also recognizes the AI-specific key:**
- When a control session is not present, the book is not bound. Book nodes must include a `document_id`. If the `document_id` is missing, an `invalid_input` error is returned, indicating which book is required.
- When a control session is present, the book is determined by the session, and the model cannot modify it.
- **New Nodes:** (Listed only once, and apply to all three types of agents and `retainpdf mcp`):

| Node | Operation | Description |
|---|---|---|
| `/library/books` | list, read | List books, search for books, read a book |
| `/library/books/{id}` | write | Change book title, tags; `invoke trash` to move to the recycle bin (requires confirmation, similar to confirming a translation). |
| `/library/books/{id}/notes` | list, write | Read and write notes. |
| `/jobs` | list, invoke `translate` | Submit a translation (within the quota; if exceeded, return "pending user approval"). |
| `/jobs/{id}` | read, invoke `wait`/`cancel`/`retry` | `wait` will wait for a maximum of 60 seconds, returning the progress. If not complete, the AI will be asked to try again later. |
| `/jobs/{id}/files` | list, read | List artifacts, provide download links or local paths (do not include PDFs in the context). |
| `/settings/translation` | read, write | Provider, model, concurrency, OCR; only write the key. |

- **Shortcuts:** Follow the practice of the first version, adding `translate_pdf`, `job_status`, and `list_books`; otherwise, use `list/read/write/invoke`.
- In the description of `retainpdf mcp`, add "First, use `list /` to see what's available."

### Step 5: Skills and One-Click Installation

```text
retainpdf agent install claude-code|codex|gemini [--dry-run]
retainpdf agent uninstall …
retainpdf agent status
```

- **Skill file:** Place it in `backend/cli/skills/retainpdf/SKILL.md` (along with `references/`), and include it in the command-line interface (`include_str!`). The version should be consistent with the command-line interface.
- Content: When to use RetainPDF, command list, `--agent`, `--json`, exit codes, how to communicate the quota and "pending user approval" to the user, and which things need to be asked of the user first.
- **Where to install:**
- Claude Code: Place the skill in `~/.claude/skills/retainpdf/`; use `claude mcp add --scope user retainpdf -- <absolute path to the command-line interface> mcp` for MCP.
- Codex: Place it in the corresponding location under `~/.codex/`.
- Always use `--dry-run` first to list the files that will be written. Existing files with the same name will not be overwritten unless `--force` is used.
- **Do not put the key in the agent's configuration:** MCP will read the key directly from the data directory by the command-line interface.
- **Check:** Add an item to `doctor` to check which agents are installed and whether the skill version is outdated.

## Not to be done

- Install as a system service (launchd / systemd).
- Directly read and write to the database from the command line, bypassing the backend (`--data` direct connection is only for backups, synchronization, and other existing tasks).
- Allow the AI to read the key, delete jobs, and restore backups.

## Documents to be modified

- `docs/core/cli/README.md`: New commands, `--agent`, `serve`, exit codes.
- `docs/api/`: `Idempotency-Key`, `awaiting_approval` and the approve endpoint, a list of endpoints where AI keys are enabled, controlling the creation of new nodes in the control tree.
- Explanations related to "agent" in CLAUDE.md.
- Handover notes (frontend):
- Connects the desktop version to the existing backend.
- Added two quota options and a "Agree and Start" button to the job card in the settings page.
- Generation type for new status values.
