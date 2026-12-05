> English translation of [docs/ops/planning/reader-ask/20261125-自带agent读书.md](../../../../../../docs/ops/planning/reader-ask/20261125-自带agent读书.md). The Chinese original is authoritative.

## Reading Page Questioning: Self-provided Agent for Independent Reading

2026-11-25 (verified on 11-26), branch `feat/ask-agent-tools`. Following [Step 2: Self-provided Agent](20261125-Step-2-Built-in-Agent.md):

Previously, the context of the book was entirely reliant on the frontend, which provided it in the prompt (position, selected text, original text and translation of that section). This limited the ability to answer questions about other sections, chapters, or the entire book.

See the usage of the API at [docs/api/16-AI/01-阅读页提问.md](../../../api/16-AI/01-Ask%20Questions%20on%20the%20Reading%20Page.md) under "Self-provided Agent for Reading".

## User Specifications (through multiple rounds of interaction)

1.  The self-provided agent reads the book through **our backend**, and the communication protocol with the frontend remains ACP.
2.  Initial version (model uses tools to read; limited to 6 rounds per question): "Too many tool calls, no direct access, which significantly impacts usability." A common problem is the lack of direct access:
    **The code should first include the material in the first question.** The tools should be comprehensive (reading several pages at a time, providing search results with sufficient context).
3.  Two rules were initially hardcoded in the code: the tool was not used if the question included selected text. This was later changed to only allow the `search_book` tool, and only once, because users requested, "If I select a word, I want to ask 'How is this used elsewhere in the book'."
4.  Finally, the user rejected the hardcoded rules: "It's not good to define it so rigidly." The final decision was to **always provide the material first, keep the tools active, and let the model decide:**
    *   Material: In addition to the selected text and the relevant section (provided by the frontend), the code also includes the section containing the selected text, the adjacent sections on the same page, and the entire page if no text is selected. If there's no text layer, the page image is included. The system prompt includes a table of contents. These elements allow the system to directly answer common questions.
    *   The same set of tools is provided for each question. The code does not remove tools based on the question's content. The model is guided by the prompt to determine when to use them (if the answer is directly in the material, it's provided directly; if the answer is clearly elsewhere, the tool is used; after using the tool, the answer is provided).
    *   A single, broad safety limit (4 rounds, 4 calls per round) is maintained. If this limit is reached, the model should provide an answer based on the existing conversation. This is a safety measure, not a rule.
    *   **Control is achieved through testing:** If the model is still trying to use tools for typical questions, the prompt or material is adjusted, and no new code rules are added (details of the changes made are documented in the "Testing" section below).
    *   Why not hardcode: The questions are incredibly varied. Hardcoding rules cannot account for questions like "Where is this word defined earlier?" or "Is this the same as what was said on page 30?". Hardcoded rules either block necessary information or allow irrelevant information. The model is more accurate when it can analyze the material and question together, but this requires constant monitoring through testing.

## Implementation

### Which book, how to read

*   The handshake includes a query parameter `job_id` (the task ID for the reading page; a virtual task `merged-…` can also be used for merged readings). The routing first checks for the character (`ask_job_id`, 400), then uses the `ask_book_document_id` from the task package (same `load_supported_job` function as the reading page; returns 404 if not found) to retrieve the book ID. In a multi-user environment, `job_id` is included in the query string, and `enforce_access` originally checked ownership based on it (virtual tasks check ownership based on the book). The agent on the local machine does not use this.
*   Environment variables are passed to the agent: `RETAIN_ASK_JOB_ID`, `RETAIN_ASK_DOCUMENT_ID`, `RETAIN_ASK_BACKEND_URL` (`loopback_base_url`: the address and port of the backend configuration; replace `0.0.0.0` with `127.0.0.1` and `::` with `[::1]`), and `RETAIN_ASK_BACKEND_KEY`.
*   **Key:** If an AI-specific key (`RUST_API_AGENT_KEYS`) is available, the first key in the sorted list is used—only interfaces registered with the `agent` can be called, which are the necessary ones for reading. If no key is configured (as is the case with the current desktop version), the main local key is used. The reason: the key is only passed to the agent's subprocess environment, not to logs or the model. The model cannot choose the address, and the requests use a few hardcoded GET requests, with the book determined by the bridge. It has the same trust level as the bridge itself (backend process). If no key is available (authentication fails), the book is not provided.
*   The reading interface: `GET /jobs/{job_id}/reader/regions` (the same interface used by the reading page, with the same page number, block number, original text, and translated text). This interface is registered with `agent`, increasing the number of available tools from 7 to 8 (the `route_manifest` table is updated accordingly). The page images use the two page image interfaces that have already been opened for the `agent`.
    No additional interfaces are added: searching is performed by the agent process on this block (the full-text index `blocks_fts` uses the task's own page number, and for merged readings, it aligns with the reading page).
    A 70-page book has a size of 1.2 MB for this section, which is loaded in the background when the session starts and remains in the process.

### Material First ( `server.py`'s `_plan`, `tools.py`'s `background` / `prefetch` / `overview`)

| Question | Material included as the first message to the user |
|---|---|
| With selected text (`_meta.retainpdf.anchor` contains selected text / original text / translation, or the question begins with the user's phrase like "I selected this section:", "The original text of this section:", or "The translation of this section:") | The selected text is already included by the frontend; the section containing the text, the adjacent sections on the same page (each section ≤ 500 words); if the question mentions "page N", the entire page is included (≤ 4000 words). The code waits up to 1.5 seconds to retrieve the book; if it fails, the material is not included. |
| Without selected text (clicking on blank space, scanning pages, asking about the entire book, follow-up questions) | The relevant page or the page mentioned in the question (≤ 6000 words; if a block number is provided, it's that block and the three adjacent sections on the same page); if there's no text layer, the page image is included. |

The system prompt also includes the page number and a two-level table of contents (≤ 3000 words, remains unchanged throughout the session and can be cached). "With or without selected text" is only used to determine which material to include, not to control the tools.

*   Where the source comes from: The frontend currently provides the source as a single string (`frontend/packages/reader/src/ask/acp-adapter.ts`'s `anchorPromptBlocks`), ending with "(RetainPDF task <task ID>, block <block number>, page <page number>"). The agent first looks for `session/prompt`'s `_meta.retainpdf.anchor` (the frontend will directly provide this in the future, using the same anchor point format as the question history), and if not found, it recognizes this string. Recognizing the string is a temporary solution: if the frontend changes the way it formats the source, the regular expression here needs to be updated (the frontend's format is pinned in the tests).
*   The history stores the question along with the material, so the model can still see it during follow-up questions.

### Tools and Loop

*   For each question, the following tools are provided: `read_pages` (up to 5 pages), `search_book` (each call includes the page number, section, and the entire original text and translation), and `view_page`. The safety limit is 4 rounds, 4 calls per round. If this limit is reached, `tool_choice = none`, and any additional calls are not executed, and the model is informed.
*   Three native tool calls are supported: Anthropic `tools` / `tool_use` (`input_json_delta` for parameter passing; the model includes the signature of the思考 block as is), OpenAI Chat `tools` / `tool_calls` (passed by `index`; the `reasoning_content` is also returned, as required by DeepSeek's thinking mode), and Responses `function_call` (`strict: false`, the item ID and reasoning item are not included when returned, `store: false`, which prevents finding the tool result). For Anthropic, the image is placed in the `tool_result`. For the other two tools, the result can only be text; images are provided as separate user messages.
*   The loop is in the core of the standard library (`AskAgent`), and the wiring only handles the stream: it produces `tool_call` and `native` (what needs to be returned to the user in this round).
*   ACP: Each tool has a `tool_call` (`in_progress`, `title`, `kind`, `rawInput`) and a `tool_call_update` (`completed` / `failed`, a summary sentence). Tool errors are returned to the model. When stopping, the tool is not waited for (the tool runs in a separate thread).
*   Usage: `used` is the context used in the last round, `_meta.retainpdf.usage` is the sum of all rounds, and there are also `rounds`, `tool_calls`, and `context` (which materials were used, which pages, how many sections, and how many milliseconds). For Anthropic, a breakpoint is added in the last message of each round for caching (in addition to the history and system messages, there are a maximum of 3 messages).

## Testing

A temporary backend is started (a temporary data directory, containing only one real task: a 70-page paper; only this task, upload, and a few lines about the book are copied into the DB, without modifying the backend on port 41000). The AI-specific key is used. The agent is started directly (`python -m retainpdf_ask_agent`, environment variables are set as provided by the bridge; the bridge section is tested with `api_tests::acp_bridge` using the real backend). The material is provided with the selected text using the format specified in the frontend `anchorPromptBlocks`. The thinking level is set to low. Each question starts a new session ("follow-up questions" are part of the previous question), and the question is asked after a 1-second delay (allowing the user to type).

**Initial version (only tools, material not provided first, limited to 6 rounds)**: Haiku asked 4 questions, each using tools (1, 3, 3, and 1 calls, respectively). The first character took 3.2-8.3 seconds. The user found this too slow.

**Final version (material provided first, tools always available)**: "First character" refers to the time from asking the question to the first thinking or body text (Haiku first provides a thinking summary), and "total" refers to the time to complete the answer:

| Group | Question | Haiku Tools / First Char / Total | Qwen Tools / First Char / Total |
|---|---|---|---|
| (a) With selected text, asking about the selected text itself | Is this translation correct? | 0 / 5.6 / 7.5 seconds | 0 / 0.6 / 7.3 seconds |
|  | Explain this section | 0 / 2.1 / 6.1 seconds | 0 / 0.8 / 22.9 seconds |
|  | What does this formula mean? | 0 / 3.5 / 8.4 seconds | 0 / 0.8 / 7.3 seconds |
|  | Selected "tensors", ask how this word is used elsewhere in the book | 0 / 2.9 / 4.7 seconds | 1 (read pages 4 and 5: definition on page 4) / 0.7 / 19.9 seconds |
|  | Follow-up: Explain it in more detail | 0 / 3.5 / 8.2 seconds | 1 (read pages 4, 5, 18, and 19) / 0.6 / 57.1 seconds |
| (b) With selected text, asking about how it's used elsewhere in the book | Selected "tensors", ask how it's used elsewhere | 1 search / 2.7 / 10.0 seconds | 1 search / 1.1 / 11.2 seconds |
|  | Selected "spectral point", where was this defined? | 1 search / 3.6 / 7.7 seconds | 1 search / 0.6 / 7.5 seconds |
| (c) Without selected text | What was discussed on page 5? | 0 (code retrieved page 5) / 3.5 / 7.4 seconds | 0 / 0.6 / 14.4 seconds |
|  | Where is the Poincaré inequality discussed? | 1 search / 4.2 / 12.5 seconds | 2 searches (in the same round) / 0.7 / 23.1 seconds |
|  | What are the main conclusions and proof steps? | 1 (read pages 1-5) / 2.6 / 11.4 seconds | 2 (read pages 1-10, two rounds) / 0.5 / 22.1 seconds |

*   Retrieval of material with selected text takes 0-1 milliseconds (the book is already loaded in the background at the beginning of the session).
*   In Haiku (b), the first time "where was this defined?" was asked, Anthropic timed out (JSON-RPC error), but the session continued. The table above shows the results of re-running that group.
*   Answer quality: (a) The answers were accurate; (b) both systems found the definition on page 2.1 and the usage elsewhere and the page number; (c) both found the appendix F and theorem F.6 (page 40) for "where is this discussed," and provided the boundary and inference of theorem 1.1 for "main conclusions."
*   Cost (based on `data/pricing`): This round of 10 Haiku questions cost approximately $0.011 (77,000 tokens input, 85,000 tokens output), and 10 Qwen questions cost approximately $0.017.

**How it was adjusted (only prompt changes, no code rules added):** The initial run used the final version, but in (a), Haiku only needed to adjust the prompt once for the follow-up question. Qwen read pages for "explain this section," "what does this formula mean," and "what does this word mean" (1, 1, and 1 times, respectively), and read pages for the follow-up questions 4 times. The prompt was modified to include the sentences: "Each time a tool is called, the user has to wait several seconds," and "If a term in the section has a formal definition elsewhere in the book, explain it based on the material and your knowledge first, and don't go searching; if you think 'reading a few more pages would be more comprehensive,' don't read; answer first, and say 'I can read page X if you want'." The follow-up question was also added to the examples of direct answers. Afterwards, Haiku (a) was 0, and Qwen was 0, 0, 0, 1, 1 - the remaining two were to find the formal definition of "tensors" on page 4, which is reasonable. Further reduction is possible by continuing to modify the prompt or providing more material (e.g., for sections with selected text, include the adjacent sections on the same page), but this will be monitored based on actual user usage.

## Known Issues

*   The source is recognized based on the string in the frontend, so the format needs to be updated if the frontend changes; the frontend can directly provide the anchor point in `_meta.retainpdf.anchor`, which will resolve this issue (this is part of the handover).
*   The search uses substring matching (case-insensitive, requires all words to be in the same section) and does not handle word forms or synonyms; consider whether to switch to a full-text index for very large books.
*   Qwen tends to read more pages than Haiku; this can only be controlled through prompt engineering, not through hardcoded rules (the user's final version is based on this).

## To Do

*   Frontend: Add `job_id` to the handshake (part of the handover); optionally provide the anchor point in `session/prompt`'s `_meta.retainpdf.anchor`.
*   Desktop version: Generate AI-specific keys (step 4, frontend session); currently using the main local key for reading.
*   Track usage in the usage dashboard (the dashboard tracks usage per task).