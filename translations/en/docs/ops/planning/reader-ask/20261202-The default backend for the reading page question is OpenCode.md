> English translation of [docs/ops/planning/reader-ask/20261202-阅读页提问默认用OpenCode-后端.md](../../../../../../docs/ops/planning/reader-ask/20261202-阅读页提问默认用OpenCode-后端.md). The Chinese original is authoritative.

# Reading Page: Questions default to OpenCode: The Backend Side

2026-12-02. Users who access the reading page will, by default, use OpenCode (which offers free models even without logging in). Frontend session testing: OpenCode 2.x uses a completely new data directory and doesn't require login.
The `opencode acp` command's `session/new` provides 7 free models (defaulting to `mimo-v2.6-flash-free`), and it answers questions correctly in Chinese. On the frontend, in the `feat/ask-opencode-default` branch, the implementation prioritizes OpenCode when an agent hasn't been previously registered, and provides an "Install" button for cases where it's not installed but the backend can handle the installation.

The backend only adds and doesn't modify:

- `backend/packages/retainpdf-providers/src/acp/agents.json`: `opencode` is moved to the first position in the `featured` section; `default_install` is added for `opencode`, making it the first to be installed (the desktop version will install it in the background after startup if `RUST_API_ACP_DEFAULT_INSTALL=1` is set). OpenCode only has a compressed package in the registry, and each platform includes a SHA256 hash. It uses the compressed package from the "[Local agent default installation](20261126-Install-Local-Agent-by-Default.md)" section: download, verify, and extract to `<data directory>/acp-agents/binary/opencode/<version>/`. The testing criteria have been relaxed from "must have an npm package" to "must have an npm package or the compressed package for the main platforms must include a SHA256 hash."
- `POST /api/v1/ai/agents/:agent_id/install`: Changed from `by(none)` to `by(web)`. This entry was initially unnamed in the contract. The contract includes `client_name`, and the frontend tests will check if it was generated according to the contract (`generate-client.mjs --check`). Adding this in a separate branch will cause the PR tests to fail. The function `installAiAgent` and the generated request function must be included in the same merge. The frontend will write the request function first.

Environment Variables: If the environment includes `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`, OpenCode will default to using models from the Cloudflare AI Gateway instead of the free models.
User Decision (2026-12-02): No changes. Users who configure these variables are making a conscious choice to use OpenCode with Cloudflare, which is also a valid option. Users who don't configure these variables will still receive the free models.
