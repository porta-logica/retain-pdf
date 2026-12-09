> English translation of [docs/ops/planning/reader-ask/20261202-默认接OpenCode.md](../../../../../../docs/ops/planning/reader-ask/20261202-默认接OpenCode.md). The Chinese original is authoritative.

# Default Integration of OpenCode (2026-12-02)

User: "We still need to optimize the AI question answering section. It would be best if we directly default to integrating with OpenCode, as it offers a free tier."

## Actual Testing

- OpenCode 2.x uses a completely new data catalog. It doesn't require login, and there are no keys from other providers in the environment. The `session/new` endpoint of `opencode acp` provides 7 free models in the `configOptions` section:
(`opencode/big-pickle`, `opencode/mimo-v2.6-flash-free`, `opencode/nemotron-3.5-lightning-free`...), with `mimo-v2.6-flash-free` as the default.
It answers correctly when asked a question in Chinese and then `end_turn`. The `initialize` function reports an `authMethods` error (`opencode auth login`), but you can still use the free models without logging in.
- When keys from other providers are present in the environment, OpenCode will choose a model from that provider as the default (e.g., when `CLOUDFLARE_*` is present locally, it defaults to the cloudflare-ai-gateway model). If you have logged into OpenCode, it uses its own configuration (locally, it's `opencode-go/...`). The user decides (2026-12-02): These variables should not be changed when starting OpenCode – the configuration is for the user, and using a specific provider is also the user's choice; those who haven't configured anything will still get the free models.
- There has long been a backend installation endpoint `POST /api/v1/ai/agents/{id}/install` (2026-11-26, SHA256 checksum verification for the package), but the frontend hasn't been connected to it yet.

## Implementation

Frontend (`feat/ask-opencode-default`):

- `AskAgent` now includes `recommended`, `tag`, `installable`, `installing`, and `installError`. `AskPort` / `ReaderAskPort` now includes `installAgent` (installs and returns to the new list; rejects if installation fails).
- Default selection: Last used (and still usable) → Recommended → First available ( `pickAgent`). Previously, the first available was the "built-in model," which meant that users who hadn't configured a model couldn't use it.
- If there are no available models, the recommended model can be installed (or the backend is already installing it): The window opens automatically and installs it. A line at the top of the window says "Installing OpenCode; you'll be able to ask questions once it's installed." If the installation fails, it displays the reason and a "Retry" button.
- If other models are available, it doesn't automatically install. The ACP popup displays a line on the first page: "OpenCode · Free Models · Install." In the "More agents" section, those that can be installed now have an "Install" button.
- Reading page host: OpenCode displays the recommended models and "Free Models." `install_status` is replaced with the fields mentioned above. Installation involves a POST request followed by checking the list every 1.5 seconds until installation is complete or fails, with a maximum of 10 minutes.
- The agent list, default selection, and installation have been moved from `AskWindow.tsx` to `window/use-agents.ts` (that file is now approaching 380 lines).

Backend (feat/ask-opencode-install, PR #275): In `agents.json`, "opencode" is now listed first in the "featured" section. The `default_install` list has been changed to `["opencode","pi-acp","claude-acp"]` (it will be installed first when the desktop application starts). The endpoint for pre-installation is now `by(web)`. The contract for this includes `client_name: installAiAgent`.

Frontend: Currently, `installAiAgent` is manually written in `frontend/packages/api/src/ai.ts`. After the backend merges it, it will be replaced with a generated request function.

## Not Implemented

- Whether free models have limits and how many: This is determined by the OpenCode team, and we will not display the limits.
- Whether to use built-in models (RetainPDF's own agent) or configure models in the settings: We have not yet integrated the free models from OpenCode Zen as the default "built-in" models.
