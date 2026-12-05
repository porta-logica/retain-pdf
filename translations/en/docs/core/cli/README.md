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
retainpdf setup                     Interactive configuration of the translation provider, model, concurrency, API key, and OCR; checks the backend if it's running.
retainpdf config show|get|set|unset|keys|path|edit
retainpdf status                    Overview of the backend, data directory, library, synchronization, and backup.
retainpdf doctor                    Performs a series of checks (exits with code 2 if any checks fail).
retainpdf backup list|create|restore <number or index> [--yes] | delete <…>
retainpdf compact [--drop-events <job number>]... [--yes]
                                    Organizes the library database (only used when the backend is not running): backs up, truncates old task outputs, removes completed task event progress, compacts the database, and switches to incremental compression.
retainpdf sync status|run|on|off|test
retainpdf sync set --folder <folder> | --webdav <address> --user <username> [--password-stdin] [--device-name <name>]
retainpdf books export [--document <book number>]...
                                    Exports the library to a Markdown folder for AI reading (<data directory>/books/); only works when the backend is running.
                                    See format in docs/api/13-书库/05-书文件夹.md.
retainpdf mcp                       MCP service for AI agents (stdio, launched as a subprocess by the agent); see the "MCP Service" section below.
```

Global parameters: `--json` (outputs JSON to a script), `--data <directory>` (data directory, defaults to the configuration file, running backend, and default location for the desktop version).

For development use only, not listed in help: `retainpdf db-snapshot dump --db <database copy> --out <file>` and `retainpdf db-snapshot diff <before> <after> [--ignore …]`,
used to compare the output of database schema changes. See [Database Contribution Guide](../contributing/database.md).

## MCP Service: `retainpdf mcp`

Starting 2026-11-25. MCP service for AI agents (Claude Code, Codex, Gemini CLI, or future AI panels in the desktop version).
stdio, each line is a JSON-RPC 2.0 message, no port; protocol version 2025-06-18 (clients should follow 2025-03-26 and 2024-11-05 versions).
See [How AI Can Access Book Data](../../ops/planning/ai-data-access/20261124-How%20AI%20Accesses%20Book%20Data.md).

The content of the books is accessed by the agent directly from the book folder (`<data directory>/books/` exported by `retainpdf books export`). Here are two tools (the two interactive blocks in the reading page question, see below):

| Tool | Parameters | Description |
|---|---|---|
| `revise_translation` | `job_id`, `item_id` (copied anchor), `new_text`, `expected_old_text` (the translated sentence), `reason` | `PATCH /jobs/{job_id}/translations/{item_id}`, `source: "agent"`, includes `expected_translated_text`.  If modified, fails the check, or the task is running, the result includes the reason and the current translation/problem list. |
| `view_page` | `side`: `source` for `document_id` + page number `page`; `translated` for `job_id` + anchor `item_id` (using `pNNN` for page number) or task's page number `page`; `width` 240～1600, default 1000 | Returns the page image (JPEG). |

- **Key:** Environment variable `RETAINPDF_AGENT_KEY` (dedicated key for AI, the backend is configured with `RUST_API_AGENT_KEYS`) takes precedence; if not found, uses the
  local key from `run/backend.json`. When using the AI dedicated key, only the interfaces listed in the registration table with `agent` are accessible; translation changes can only be recorded as `agent`.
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