> English translation of [docs/ops/planning/translation-agent/20261119-初译工具.md](../../../../../../docs/ops/planning/translation-agent/20261119-初译工具.md). The Chinese original is authoritative.

# Initial Translation Tool: Comprehensive Search, Terminology Lookup, and Contextual Error Correction

2026-11-19.

## Background

User (11-19): "The current agent doesn't provide tools, which significantly limits its capabilities. It can't search, which is very inconvenient. Is it possible to directly integrate with pi?"
Later, the user stated: "Pass it to the backend team to implement the three tools for full-book search." This request originated from the frontend conversation.

Current Situation:

- Each role makes only one request per page. Tools are used solely to enforce submission, and the `tool_choice` parameter specifies which tool to use.
- The model only sees the current page and a context window (approximately 7000 tokens).
- The model cannot see how a word is used elsewhere in the book or how it was translated on previous pages. It also cannot see terminology entries and ambiguity lists that exceed the context window.

## User Requirements

1. **Invocation Method:** Use native tools, initially only with Anthropic.
   - OpenAI: The tool will not be activated for this version. Behavior will remain the same as before.
   - Reason: The shared request layer (`request_chat_content`) and the Rust executor for OpenAI only return text and do not provide `tool_calls`. Implementing this requires changes in two layers.
   - This will be implemented after the `agent_lab` has compared the performance of the tools.
2. **Self-Checking as a Tool:** After the model submits its translation, the program will continue to perform chunk-by-chunk validation and terminology checks. If errors are found, the problem will be appended to the same conversation thread, allowing the model to resubmit only the problematic sections.
   - If this were implemented as a tool, the model would have to write the entire draft page as parameters, and then write it again during submission, effectively doubling the token usage.
   - Backslashes in formulas would need to be escaped in JSON parameters. The switch to plain text submissions (10-31) was made to avoid this issue.
   - The automatic checking system will prevent the model from forgetting to use the tools.
3. **Online Search (for official translations of names and titles):** This will not be implemented in this version. The content of the book would be sent to an external service, and the choice of service and whether to implement this at all has not yet been decided.
4. **Pi Integration:** Pi integration will not be included in this version. Concerns:
   - Pi includes bash and file writing capabilities, which could potentially induce the model to execute commands based on the text in the user-uploaded PDF.
   - It would require an additional Node runtime.
   - It would bypass the shared request layer (usage tracking and rate limiting).
   - The continuation and request caching mechanisms would need to be re-implemented.

## Implementation

`backend/translation-agent`: Uses only standard libraries:

- **`tools.py`**: `BookTools`: Constructed by the scheduler, this module holds the original text of each page, the terminology table (using the same object as the scheduler), and the translated text of previously translated sections. It provides two tools:
  - `search_book(query)`: Searches the entire book for English words (case-insensitive).
    - Returns the original sentence, including the page number, block ID, and category. If the page has already been translated, it also returns the translated text for that block.
    - When the query contains Chinese characters, it searches within the translated text of previously translated sections to see if the same wording has been used before.
    - Prioritizes results from pages close to the current page, up to a maximum of 8 results, with each result containing a maximum of 240 characters. If more than 8 results are found, the model is informed of the total number of results.
  - `lookup_term(source)`: Looks up the complete terminology entry based on the original text.
    - Returns the translation, category, status, scope, reported chapters, description, the number of times each translation has been reported, the first occurrence of the term, and an ambiguity list (up to 5 entries).
    - If the term itself is not found, it lists entries that contain the term, up to a maximum of 5 entries.
  - Read-only: The tool does not modify the terminology table or the content of other pages.
- **`agent.py`**:
  - When tools are enabled, the initial translation process uses `_converse`: The model calls the tools, the program executes them, and the results are returned to the model as `tool_result` until the model submits its translation.
  - The entire response (including the thinking block) is appended to the conversation.
  - A page allows for a maximum of 3 tool calls per round, totaling 8 calls. After the limit is reached, the next round sets `tool_choice: none`, allowing only submission. Exceeding the limit in a single round results in a message indicating that "the number of calls has been exceeded." The tool definition is included, and the prefix for prompt caching remains unchanged.
  - The breakpoint for prompt caching is only set on the last message. There are a maximum of 4 breakpoints, and the server will search for the previous cache prefix.
  - After submission, the program checks for errors in the translated blocks (second and third attempts) and appends the following to the same conversation thread: `{check: [{id, problems}], required_ids}`. This avoids sending a separate request for re-translation.
  - The system prompt includes a description of the tools (`TOOLS_PROMPT`). When tools are not enabled, the request remains unchanged, so the `PROMPT_VERSION` is not incremented.
  - For blocks where tools are used, `meta.tools_version` is set to `agent-tools-1`.
- **`runner.py`**: When `DocumentRun(tools=True)` is called, `BookTools` is created. Before processing each page, the current page is recorded, and after processing each page (including pages read during continuation), the translated text is stored. After the entire document is processed, the agent's tools are removed.
- **Editor Events**: A new `tool_call` event is added with the following fields, which the frontend uses to display "what was searched":
  - `page`, `role` (currently only "translator");
  - `tool` (`search_book` / `lookup_term`);
  - `query` (maximum 80 characters);
  - `found` (number of matches found, number of entries found);
  - `error` (only present when an error occurs, e.g., "number of calls exceeded").

  Multiple tool calls for a single page are considered a single `translate_call` and are not sent as separate events. After checking for errors, a `retry` and `translate_call` event are sent as usual.
- **`agent_openai.py` (OpenAI protocol translation layer)**: If a request includes tools that are not intended for forced submission (`tool_choice` is "auto" or "none"), an error is immediately returned. The request is not treated as a forced JSON submission.
- **`agent_lab`**: Added the `--tools` flag. The `summary` now includes `tools`, `tool_calls`, and `tool_calls_by_tool`.

## Not Implemented

- **Formal Process** (`agent_flow.py`): Tools are not enabled in this version, and the workflow remains the same.
  - First, compare the performance with and without tools in `agent_lab` based on quality, request count, tokens, and cost. Once the results are significant, integrate the tools into the formal process and promote them to the proofreading and editing stages.
  - The comparison must be performed using the actual model (Haiku), and the user must confirm the cost beforehand.
- The performance of adding tools in a loop on Haiku needs to be tested: Previously, the thinking token count was 0 when using tools. With `tool_choice` set to "auto", the model should now consider the use of tools.
- Multiround tools for the OpenAI protocol: The shared request layer and the Rust executor need to be able to return `tool_calls`, which will be implemented in a separate branch.

## Verification

- `backend/translation-agent/tests/test_tools.py`:
  - Search: Does not search the current page; only recognizes whole words; sorts results by proximity; includes existing translations; searches for Chinese characters in translated text; limits the number of results.
  - Terminology Lookup: Retrieves complete entries and ambiguity lists; if the term is not found, lists entries that contain the term.
  - Multiround Loop: Returns the entire thinking block; has only one caching breakpoint; the `tool_call` event is generated; switches to `tool_choice: none` when the call limit is reached.
  - Errors are reported and re-translation is triggered in the same conversation thread.
  - When tools are not enabled, the request remains unchanged; the scheduler passes the translated text from the previous pages to the search function.
- `test_agent_openai.py`: Tests that multiround tool requests result in an error under the OpenAI protocol.
- `test_agent_lab.py`: Verifies that the `--tools` flag works correctly and counts the number of tool calls.