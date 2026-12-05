> English translation of [docs/ops/planning/translation-agent/20261029-翻译agent独立成包.md](../../../../../../docs/ops/planning/translation-agent/20261029-翻译agent独立成包.md). The Chinese original is authoritative.

# Translation Agent as a Package (2026-10-29)

User: Focus on optimizing the translation agent. Initially, create a package. Later, create a separate agent for layout adjustments, and they will work together. The user will define the package names:
`retainpdf-translation-agent` (this step) and `retainpdf-layout-agent` (future).

## Package

`backend/translation-agent/` (`retainpdf_translation_agent`):  Details are in the README file within the package.

- **Interface:** `contract.py` (`translation_agent.v1`): `PageInput` (a page's blocks) → `BlockResult` (translated text for each block, validation issues, request count, status);
  `RevisionRequest` (layout agent's request for revisions: which block, current translation, reason, maximum number of characters to display).
- **Translation:** `translate_page`:  Port the existing system from the testing environment (one page at a time, tool calls returned, mandatory checklist, continuation group `[[BREAK]]`, re-translation for failed results).
- **Revision:** `revise` (new):  Only revise the specified blocks, using the other blocks on the same page as context. The model should calculate the current word count and the minimum number of words to remove (the model may not be accurate in counting).
  Word count is calculated based on the displayed characters (footnotes count as 1 character, formulas count as half their source code length). If it still exceeds the limit, revise it again.  When shortening is required, do not report "too short."
- **Use only standard libraries** (use `urllib` for model calls).  The testing environment is fixed to ensure this package can be safely installed in any of the translation, layout, or production processes.
- Test with 11 (dummy) models.  Modify the testing system `devtools/agent_lab/` to use this package.

## Inclusion in Repository

The following files should be included in the repository: workspace files (`backend/pyproject.toml`, `uv.lock`), CI (import checks + package testing), Docker lock file (copy only `pyproject`, runtime image will not be built yet – not used in the production process), necessary files for publishing source packages, `PYTHONPATH` for local development scripts, checklist for `CLAUDE.md`, and `docs/core/contributing/backend.md`.

## Actual Test (Haiku 5.5)

- The entire sample document was processed through the package: 41 out of 41 passed, with 3 requests.
- 5 blocks were revised (limit is 50%-90% of the current word count): 4 blocks met the criteria (41→20, 151→83, 26→13, 55→49). The abstract, initially 154 words, was requested to be ≤107, but was only reduced to 121.
  Dense paragraphs were reduced by more than 30%, but it is difficult to avoid losing content. In such cases, the layout agent should use smaller fonts.
- Revision rules (to be confirmed by the user): First, simplify the wording. If it still exceeds the limit, remove unnecessary modifiers and examples. Core meaning, formulas, markers, and numbers must be preserved.

## How to cooperate with the layout agent (next step)

The layout agent identifies blocks that do not fit → try reducing font size → if reducing the font size does not resolve the issue, send a `RevisionRequest` (including the maximum number of characters that can fit) → the translation agent's `revise` function →
If the result meets the requirements, use the new translation. If it does not meet the requirements (`still_too_long`), keep the shorter version and try reducing the font size again. If the reduction is too large (e.g., more than 30%), consider layout adjustments first.