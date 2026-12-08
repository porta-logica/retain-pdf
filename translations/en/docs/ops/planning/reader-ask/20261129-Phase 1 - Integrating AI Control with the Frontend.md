> English translation of [docs/ops/planning/reader-ask/20261129-前端接AI控制树第一期.md](../../../../../../docs/ops/planning/reader-ask/20261129-前端接AI控制树第一期.md). The Chinese original is authoritative.

# Frontend Integration with AI Control Tree - Phase 1

2026-11-29. Backend #259 (AI Control Tree - Phase 1) was merged into the local main branch. Users on the backend might say, "You're making the frontend connect."
For details on the handover process, see the `docs/core/frontend/backend-changes-handoff.md` document, and for the overall solution, see the [AI Control Tree](20261129-AI-Controlled%20Trees.md).

## Three Areas of Integration

1. **Local Agent with Book Information:** The `openSession` function in `ask-port.ts` now includes the `job_id` (passed as `merged-…`) and `conversation_id` when connecting the local agent.
- The bridge will associate these pieces of information with the control session for that connection.
- Previously, the local agent had to retrieve this information from `data/jobs` itself.
2. **Modified Translation Confirmation Card:**
- The bridge first sends a `tool_call` (e.g., `retainpdf-control-N`, `kind: edit`) containing the diff (where `path` specifies the block number, and `oldText` and `newText` are the original and new translations), and then sends a `session/request_permission` request.
- `acp/parts.ts` records the diff in the card (`artifact.diffs`); even subsequent `completed` or `failed` statuses retain the diff information.
- `window/edit-diff.tsx`: When the user clicks, a card appears displaying "Edit this translation", showing "Original / Modified."
- It performs a character-by-character comparison (longest common subsequence), highlighting only the characters that have changed; single characters between changes are included to avoid fragmentation.
- For very long sections, only the first and last 24 characters are displayed; for sections that are extremely long (original x new > 400,000), only the first and last parts are shown.
- The buttons are displayed according to the options provided by the bridge: "Edit" is the primary button, "Never ask again" is the secondary option, and "Don't edit" is the least prominent. Clicking a button returns `{outcome: selected, optionId}`.
- Even if the user hasn't clicked anything (i.e., the translation hasn't been edited or rejected), the same "Original / Modified" information is displayed within the tool card.
3. **"Ask Me Before Editing Translations" Switch:**
- A `setConfirmEdits` endpoint is added (`PATCH /ai/ask-settings {confirm_agent_edits}`), and this key is added to the simulated data.
- The "Memory" panel is renamed to "Memory and Settings" and moved under "Allow AI to use memory."
- This is only displayed when the backend returns this key. When disabled, it displays a message: "The AI edits translations directly, without prompting you with a card. Edited translations are still recorded in the revision history and can be reverted."
- If the user clicks "Never ask again" on the card, the backend will disable it, and this switch can be used to re-enable it.

## When Will It Take Effect?

The three types of agents have not yet been switched to use the control tree (backend phase 2). Therefore:
- The 3rd item is available immediately.
- The 1st and 2nd items will only be available in phase 2, when the local agent actually starts using the book information, and the AI starts displaying this card when editing translations.

## Verification

- Unit Tests:
- Record differences in the card, and keep them after the `completed` status.
- Perform character-by-character comparisons (for the few scattered changes, only mark those specific characters, both the old and new versions should be spelled out as in the original text).
- Card button order and `optionId`.
- The connection address of the local agent should include `job_id` and `conversation_id`.
- Settings panel and port configurations.
- Development Environment (41000 already has `/ai/control/*`): Open "Memory and Settings," a `GET /ai/ask-settings` request should return `confirm_agent_edits: true`, indicating that the toggle is displayed as "on" (only check if it's displayed as on, without modifying the user's settings).
- Review the confirmation card drawing in the small page.
- Completed all frontend tests.
