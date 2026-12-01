> English translation of [backend/translation/retainpdf_translation/workflow/phases/README.md](../../../../../../../backend/translation/retainpdf_translation/workflow/phases/README.md). The Chinese original is authoritative.

# Translation Stages

The various stages of the full-book translation process are summarized in `workflow/stages.py` and used by `book_flow` and `streaming_flow`:

- `continuation.py`:
  Initial processing of continuous paragraphs, along with cross-reference/cross-page continuity checks assisted by the provider.
- `continuation_memo.py`:
  Saving the results of the continuity checks for reuse during retries.
- `policy.py`:
  Page layout and block classification stages.
- `batch_translation.py`:
  Adaptation layer for batch translation.  It calls `scheduling/` and `batch_runner.py`, but doesn't handle the queue details itself.
- `repair.py`:
  Reconstruction of garbled text, agent-based fixes, and final cleanup of untranslated sections.
- `events.py`:
  Stage events and progress messages.

Do not include provider HTTP clients, rendering preheating, or page file discovery logic in this module.