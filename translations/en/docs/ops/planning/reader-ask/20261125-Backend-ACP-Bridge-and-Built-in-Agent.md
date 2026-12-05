> English translation of [docs/ops/planning/reader-ask/20261125-后端ACP桥和自带agent.md](../../../../../../docs/ops/planning/reader-ask/20261125-后端ACP桥和自带agent.md). The Chinese original is authoritative.

# Question Answering on the Reading Page: Backend ACP Bridge and Built-in Agent

2026-11-25. The frontend solution is in the file "20261125-reading-page-question.md" in the same directory (frontend branch: feat/reader-ask, merged with the question window). The question window only uses the [ACP](https://agentclientprotocol.com/protocol/overview) protocol. The browser connects to the local bridge via WebSocket, and the bridge forwards the requests to a child agent process.

## User-Defined Requirements

- The bridge is **entirely on the backend** (not in the desktop shell). The frontend only needs a single WebSocket address. The path to start a local process needs to be secured with multiple layers of protection on the backend (see "Security").
- **Implement ACP first**, then implement the remaining two features (parsing article rules and scanning directory page) later.

## API (for Frontend)

1. `GET /api/v1/ai/agents` (signed, by web): Lists the available agents.

   ```json
   {
     "agents": [
       {"id": "retainpdf", "name": "RetainPDF Built-in Model", "kind": "builtin", "available": true, "reason": ""},
       {"id": "claude-code", "name": "Claude Code", "kind": "local", "available": true, "reason": "",
        "launch": "claude-agent-acp", "install": "npm install -g @agentclientprotocol/claude-agent-acp"},
       {"id": "codex", "name": "Codex", "kind": "local", "available": false, "reason": "Codex command not found"},
       {"id": "gemini", "name": "Gemini CLI", "kind": "local", "available": true, "reason": "", "launch": "gemini --acp"}
     ],
     "local_agents": {"enabled": true, "reason": ""}
   }
   ```

   When `local_agents.enabled = false` (server, Docker, multi-user, listening on non-loopback address, `RUST_API_LOCAL_AGENTS=0`), only the built-in agent is available.  All other local agents are `available: false`, and the `reason` field explains why.

2. `GET /api/v1/ai/agents/{agent_id}/acp` (WebSocket): Each text message is a JSON-RPC 2.0 request (ACP is sent as is; the bridge does not modify the protocol).
   - Authentication: `X-API-Key` header or `?api_key=` (browser WebSockets cannot include headers; request logs do not record query strings). The source is checked according to the CORS policy.
   - Built-in agents require model configuration (query parameters): `model`, `base_url`, `api_protocol` (`openai` / `openai_responses` / `anthropic`), `thinking`, `credential_ref` (reference to a key in the credential store; no plaintext keys are accepted).
   - The bridge only makes one modification: For `session/new` and `session/load` requests from the client, if `mcpServers` does not contain `retainpdf`, it automatically adds it (as `retainpdf mcp`, with the AI-specific key). If `cwd` is empty, it is populated with the book's directory. All other messages are forwarded as is, and `session/request_permission` is also forwarded to the browser.
   - The agent process ends when the connection is closed. The connection is closed if the agent exits (exit code 1011, with the reason including the agent's exit code and the last few lines of stderr).
   - If the agent is not available (e.g., the agent does not exist, the local agent is not running, credentials cannot be read), an HTTP error is returned instead of upgrading the connection.

3. Question Answering Records (future, third branch): Stores conversations and anchors per book and replays ACP's `session/load`.

## Built-in Agent

- Python, `retainpdf-pipeline ask-agent` (same environment as the translation worker): Communicates with the ACP backend via standard input/output, and the bridge treats it as a regular agent.
- `initialize`: `promptCapabilities.image = true` (screenshot of the scanned page), and other features will be implemented later.
- `session/prompt`: The agent provides streaming responses using the model specified in the request, including `agent_thought_chunk` (thought process from the model) and `agent_message_chunk` (the main text).  It then sends `usage_update` (ACP's `used` and `size` are filled in accordingly), and input/output/cache hit tokens are placed in `_meta.retainpdf.usage` (ACP's `usage_update` does not have these fields yet). Anthropic enables prompt caching.
- The first few turns of a conversation are stored in the process (lost if the connection is closed). This will be replaced with proper record keeping, at which point `session/load` can be used.
- In the first version, no external tools are used (the book's context is provided to the prompt on the frontend: position, selected text, and the translation of the surrounding text). `retainpdf mcp` is used by external agents.

## Security

A local agent (Claude Code, Codex, which can execute commands locally) is only started under the following conditions:

- Single-user mode (multi-user mode is disabled).
- The backend is listening on a loopback address (Docker and server deployments listen on `0.0.0.0` and are automatically disabled). The environment variable `RUST_API_LOCAL_AGENTS=0` is not set.
- The `Host` header in the initial handshake is either a loopback address or `localhost`, and does not include `Forwarded` or `X-Forwarded-For` (not allowed if the request is proxied or shared on a local network).
- The source is checked according to the CORS policy (`OriginPolicyConfig::allows_origin`), and `null` is not accepted.
- Only commands listed in the registration table are executed, and no client-provided parameters are accepted.

Built-in agents cannot execute arbitrary programs locally and can be used on servers.

## Phases

| Phase | Branch | Description |
|---|---|---|
| 1 | feat/acp-bridge | Implement agent listing, WebSocket bridge, security gateway, and add `retainpdf mcp`. Set up the starting process for the built-in agent (before phase 2, it will report "not installed"). |
| 2 | feat/ask-agent | Python built-in agent: ACP backend, streaming support for three protocols (thought, text, usage, cache). |
| 3 | Future | Question answering records (stored per book, listing, deletion, `session/load`). |