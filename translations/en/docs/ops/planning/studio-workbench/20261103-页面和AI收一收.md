> English translation of [docs/ops/planning/studio-workbench/20261103-页面和AI收一收.md](../../../../../../docs/ops/planning/studio-workbench/20261103-页面和AI收一收.md). The Chinese original is authoritative.

# Pages and AI Improvements

2026-11-03. A product manager agent reviewed the entire Studio, while a designer agent examined the integration of Studio and RetainPDF. Based on the suggestions, the user decided to prioritize two tasks: cleaning up blog remnants and refining the AI functionality. On the same day, it was decided to merge two repositories into a single one named RetainPDF, with `frontend/studio` as the primary codebase. The "AI panel follows the author" feature, previously implemented in notes-studio, was moved over.

## Key Points from the Product Review (related to this iteration)

*   The user's primary use case is asking the AI questions about materials, having it explain, research, and generate content. 27 out of 28 conversations in the `chats/` directory used the "pi" AI model.
*   Legacy blog features are causing clutter in the notes:
    *   Each page defaults to displaying the publication date, type, and draft/published status.
    *   New pages include the placeholder text "Start writing from here."
    *   Dates are recorded in UTC.
    *   The terms "article" and "page" are used inconsistently in the interface.
*   There are currently more than seven AI entry points, with settings divided into three locations: Settings > AI Models, Panel ⚙️ Model and Account, and Terminal ⚙️ AI Assistant Settings.

## User Decisions

*   **Pages:**
    *   The interface will consistently use the term "page."
    *   Blog attributes will only appear on published pages, and the "Publish to Blog..." option will be moved to the "..." menu on each page.
    *   New pages will have a blank body.
    *   Dates will be recorded based on the user's local time.
*   **AI Entry Points:**
    *   Keep: Right-hand AI panel (sidebar, full-page), ⌘J, floating window, and dedicated window.
    *   Remove: ⌥↩ / ⇧⌥↩ (shortcut for sending a sentence to the background AI), the "Start AI" button and its settings in the terminal.
*   **Prioritize "pi":** Claude Code and Codex will be moved to "Settings > AI > Advanced" and will only appear in the panel when explicitly enabled. If the switch hasn't been toggled, the user is considered to be using "pi."
*   **Consolidate AI Settings:** The "AI" section in Settings will be reorganized into a single group with sub-sections for "Model and Account," "Image Recognition," and "Advanced." The ⚙️ button on the panel will directly open the "Model and Account" settings.

## What Was Done (branch `studio/ai-converge`)

1.  **AI Panel Follows the Author:** This feature was moved from notes-studio (commit 7f4985d).
    *   The title was changed, and the "Current Page" label updates accordingly.
    *   The panel now lists recently opened pages.
    *   When selecting only a few characters, the AI is informed of the specific characters.
    *   When the input field is focused, the selected area in the article remains highlighted.
    *   When the AI is processing, selected content is queued to be included, preventing interruptions.
2.  **Pages No Longer Include Blog Features:**
    *   The header of draft pages now only includes the title, icon, cover, tags, and description.
    *   The "Publish to Blog..." option has been moved to the "..." menu.
    *   New pages have a blank body.
    *   A new `localDay` property has been added, and both new pages and copies will record the date based on the user's local time.
3.  **Replaced "Article" with "Page":** 142 instances of "article" in the interface were changed to "page." The instructions provided to the AI and the context sent to the AI were not modified.
4.  **Removed ⌥↩ and the "Start AI" Button in the Terminal:**
    *   The files `server/ai/instructions.mjs` and `AgentsDialog` were deleted.
    *   The task mechanism has been preserved for PDF recognition.
    *   The "Ask AI in the terminal" feature remains.
5.  **Prioritized "pi" and Consolidated AI Settings:**
    *   The `agent-settings.mjs` file was rewritten to only store the ACP (Agent Control Panel) redirect for each AI, and the on/off switch exists in `agents.on`.
    *   New files `ModelsSettings.tsx` and `AgentsSettings.tsx` were created.
    *   The `STUDIO_AGENTS_ON` environment variable is used in browser testing to enable the Claude and Codex placeholders.
6.  **Testing:** When opening Studio, the application now waits for the first SMILES and SDF blocks to be rendered. The "Library" test will now include an additional SMILES block, which previously caused the test to fail, both in the main branch and in this branch.

## Still Undecided

*   Whether the right-hand panel should be automatically hidden or not when the application is opened. The AI features in the panel could conflict with the user's desire to "see, remember, and ask the AI simultaneously." The frontend conversation and the backend implementation will remain unchanged until the user makes a decision.
*   The author's Studio.app is still running on notes-studio and needs to be switched to `frontend/studio` to take advantage of these changes.