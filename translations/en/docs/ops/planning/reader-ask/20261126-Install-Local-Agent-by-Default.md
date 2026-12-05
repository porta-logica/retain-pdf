> English translation of [docs/ops/planning/reader-ask/20261126-本机agent默认安装.md](../../../../../../docs/ops/planning/reader-ask/20261126-本机agent默认安装.md). The Chinese original is authoritative.

# Default Installation of Local Agent

2026-11-26. Branch `feat/acp-agent-install` (backend part; changes to the desktop shell and frontend pages are documented in the "Backend Agent Installation" section of [Backend Changes Handover](../../../core/frontend/backend-changes-handoff.md).

Followed by [ACP Official Registration Form](20261126-ACP-Official-Registry.md): This version only recognizes agents installed via PATH. If an agent is not installed, it provides a terminal command.

## User Decisions (2026-11-26)

1. The local agent should be "installed by default for all desktop versions": Specifically, this includes `@earendil-works/pi-coding-agent` (command: `pi`) with the `pi-acp` adapter, and the Claude Code adapter `@agentclientprotocol/claude-agent-acp` (command: `claude-agent-acp`).
2. Gemini CLI on the recommended list is replaced with Google Antigravity (registration form ID: `antigravity-acp`). Gemini will still be listed, but it will not be on the recommended list.

## Implementation

### Installation Directory

`<data directory>/acp-agents/` (the data directory is `RUST_API_DATA_ROOT`, and for desktop versions, it's under the user's data directory):

```
acp-agents/
  npm/<registration form ID>/<version>/            Private prefix used by `npm install --prefix`
    node_modules/.bin/<command>
  binary/<registration form ID>/<version>/<cmd>    Uncompressed files, `cmd` is a snapshot (./agy_acp_server.par)
  .staging/<registration form ID>.<random>/       Used during installation; renamed and moved after installation
```

- **npm Package:** `npm install --prefix <temporary directory>/prefix --no-audit --no-fund --no-update-notifier --loglevel=error <package@version from snapshot>`. This avoids modifying the user's global prefix. The npm cache uses the user's default location (`~/.npm`), with content validated by hash. If the validation fails, it will not be treated as a successfully installed package. Previously, issues were caused by `npx`'s installation directory (`~/.npm/_npx`), not the cache.
  - Source of npm and node: First, check `RUST_API_NODE_DIR` (the Node bundled with the desktop version: contains `node` and `npm`); otherwise, use the npm found in PATH. When starting npm, the Node directory is placed at the beginning of PATH (npm itself is `#!/usr/bin/env node`).
  - When starting a hosted npm package, the PATH for the subprocess includes the Node directory, then the prefix's `node_modules/.bin`, and finally the original PATH.
  - The `.bin` directory is included so that `pi-acp` can find `pi` (it searches for `pi` in PATH). Therefore, the hosted `pi-acp` will always use the `pi` from the same directory and will not use the user's own older version.
  - Dependencies (`pi-acp` requires `pi`) are installed into the same prefix. The version is pinned in `agents.json`: `requires.pi-acp.version = 1.6.1` (the latest version on npm as of 2026-11-26, requires Node ≥ 22.19). The installation command (`install` field) does not include the version.
  - npm creates relative symbolic links for `.bin`, which remain usable even after the entire prefix is renamed and moved (verified).
- **Archive:** Obtained from the snapshot for the platform. The sha256 hash is calculated while downloading and fails if it doesn't match the snapshot. The archive is extracted to a temporary directory (zip rejects entries with ".." and absolute paths; `tar.gz` uses `tar`'s `unpack` function, which also avoids writing to directories outside the target directory). The `cmd` must be present, and on Unix systems, the permissions are changed to 755. Parameters and environment variables are taken from the snapshot.
  - Only `.zip`, `.tar.gz` / `.tgz` are supported. The registration form also includes `.tar.bz2` (for Goose's 6 platforms), `.exe`, and bare executables without extensions, which are not installed, and the `install_status.reason` field indicates the reason.
  - **Archives without sha256 values are not installed** (cortex-code, corust-agent, cursor, devin, junie, stakpak, vtcode).
  - The maximum size of a single file is 2 GB; connections time out after 15 seconds, and data segments time out after 60 seconds.
- **When there are multiple installation methods for an agent:** If an npm package is available and can be found, use npm; otherwise, use the archive for the platform; Python (uv) packages are not installed (consistent with the `uv tool install` command).
  The Claude Code adapter has both options: the desktop version uses Node and npm; if there is no Node or system npm, the compressed archive is used (the snapshot includes sha256 values for darwin/linux).

### No Incomplete Installations

- Everything is first installed into `.staging/<registration form ID>.<random>/`. After successful installation (npm exit code 0, and the required command is in `.bin`; the sha256 of the archive matches), it is renamed to `npm|binary/<id>/<version>`. When reinstalling the same version, the old directory is first renamed and moved, and the new version is moved into place before deleting the old one.
- If the installation is interrupted (backend killed, network disconnection), only the directory in `.staging` remains, and **it will not be recognized as installed**. The temporary directory for the same agent will be cleared before the next installation.
- After installing a new version, the other versions of the same agent and any installations using different methods are deleted.
- Only one instance of the same agent can be running at a time: the process is registered (`install::begin`), and if another installation attempt occurs, it returns an error indicating that the agent is already being installed. The data directory is only written to by one `rust_api` process to avoid file locks.

### Verification

Check the installation directory first, then PATH (logic consistent with the ACP official registration form):

1. Installation directory: The `binary/<id>/<version>/<cmd>` file can be executed; the `npm/<id>/<version>/node_modules/.bin/<command>` file can be executed, and another command required by `requires` is also in the same directory or in PATH. The version in the snapshot takes precedence, and older versions are also recognized (the default installation will replace it with the snapshot version).
2. The command is available in PATH (same as before).

### API (Additions Only)

- `GET /ai/agents`: Each local agent has an additional `install_status`: `state` (`missing` / `installing` / `installed` / `failed`), `managed`, `installable`, `method` (`npm` / `binary`), `installed_version`, `error` (reason for failure), and `reason` (reason for not being able to install). This is not available for built-in agents or when the local agent is disabled. The state is only in memory: it is recalculated after a restart, and the reason for failure is lost.
- `POST /ai/agents/:agent_id/install`: Installs the agent in the background and returns the agent's information immediately; returns 202 if installation has started or is in progress, and 200 if the installation directory already contains the snapshot version. The `signed by` field is set to `none` (for desktop versions; the read page is not yet connected). The `agent_id` is already classified as `Nested` (not belonging to any user) in `classify_param`, so it does not need to be changed. The route goes through `route_access.rs` for access control (gate is closed in multi-user mode).
- Gate and local agent startup are the same as before (`acp/gate.rs`): single-machine, backend listens only on the local machine, `RUST_API_LOCAL_AGENTS` is not set to 0, `Host` is the local address, and no proxy is used. CORS checks the `Origin` header from the browser. Returns 404 if not recognized, 400 for built-in agents, and 409 if not installable (`error.details.reason = agent_not_installable`).
- The `ai-agents.v1` contract is synchronized: adds `AgentInstallView`, `InstallState`, `InstallMethod`, `AgentView.install_status`, and new APIs do not include `client_name` (the frontend adds it when generating the client).

### Default Installation

- `agents.json` adds `default_install: ["pi-acp", "claude-acp"]` (pinned for testing: both are in the snapshot, not hidden, and have npm packages).
- When the backend starts, if `RUST_API_ACP_DEFAULT_INSTALL` is set to `1` (`true` / `on` / `yes` also works), and the local agent is enabled, a background task is spawned using `tokio::spawn` to install them one by one from the list: agents already in the installation directory with the snapshot version are skipped; agents already installed in PATH by the user are skipped (no second installation of user versions); agents in the installation directory with older versions are replaced with the snapshot version; agents that cannot be installed (e.g., npm not found) are only logged. This does not block startup, and failures are only logged and added to `install_status`. Not run in unit tests.
- The server and Docker do not have this switch; if not set, it behaves as before and installs nothing.

### Antigravity

- Removed from `hidden` and placed in the `featured` section in the original location for Gemini (3rd position).
- It is not recognized in PATH (the archive contains `agy_acp_server.par`), but the backend recognizes it when installed in the installation directory: `binary/antigravity-acp/1.5.2/agy_acp_server.par`. On Linux, the `--uid=` flag is included in the snapshot. When not installed, the `reason` indicates "RetainPDF can download and install it (address)".
- Testing only uses locally created fake zip/tar.gz files and a local HTTP server. It does not download or run the actual Antigravity (the permission system prevents running downloaded executables). For real-machine installation of Antigravity, the user needs to click it once to initiate the handshake.

## Local Testing (2026-11-26)

Temporary installation directory (deleted after testing), PATH contains npm 11.19.1 / node 26.8.2:

- Backend code `install_agent` installs pi-acp: takes 75 seconds to install (`pi-acp@0.0.35` + `@earendil-works/pi-coding-agent@1.6.1`, 170 MB), `.staging` is cleared, `install_status` is `installed`, `managed: true`, `installed_version: 0.0.35`; `.bin/pi` and `.bin/pi-acp` are relative symbolic links.
- Starting with the method defined in `prepare_agent` (hosted `pi-acp`), `ACP initialize` takes 3.2 seconds, and `session/new` takes 2.2 seconds (no errors, no model calls). It uses the hosted `pi` 1.6.1, not the user's own `pi` 1.1.0.
- `session/new` for pi-acp writes to the user's directory `~/.pi/pi-acp/session-map.json` (this is the `pi-acp`'s own behavior and is independent of where it is installed).

## To Be Determined (Not asked from user, proceed with the default below)

- **Whether desktop versions come with Node, and how:** The backend supports both options, only recognizing `RUST_API_NODE_DIR`. It is recommended to include the official Node (≥ 22.19, required for pi), which is approximately 40 MB when uncompressed for macOS/Linux; to save space, Electron can be used as Node (`node` is a small script named `ELECTRON_RUN_AS_NODE=1`, and a set of npm packages are included); the method for finding `node` in the npm shell on Windows is different and not recommended. If Node is not included and the user has not installed Node, `pi-acp` cannot be installed (the reason indicates that npm cannot be found), and the Claude Code adapter uses the compressed archive on platforms where it is available.
- **The version of `pi` is pinned to 1.6.1:** When refreshing the snapshot, check for new versions of `pi` and update `agents.json`.
- **The npm cache uses the user's `~/.npm`:** To completely avoid the user's directory, you can add `npm_config_cache=<installation directory>/.npm-cache`, but this will create a cache on each machine.
- **Agents already installed in PATH by the user are not installed again by default:** The user's own version may be very old (e.g., `pi` 1.1.0), but installing a second copy for the user makes it more difficult to determine "which one is being used". To use the hosted version, the user can click "Install" on the page (the `POST …/install` command will install even if it's already in PATH, and the hosted version will be used by default).
- **Installation status is not persisted:** The reason for failure is lost after a restart; if the history of failures needs to be displayed, a file needs to be added.