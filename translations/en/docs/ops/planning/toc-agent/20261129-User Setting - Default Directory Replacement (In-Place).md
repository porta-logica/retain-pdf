> English translation of [docs/ops/planning/toc-agent/20261129-用户定：目录默认原位替换.md](../../../../../../docs/ops/planning/toc-agent/20261129-用户定：目录默认原位替换.md). The Chinese original is authoritative.

# User Requirement: Default In-Place Replacement for the Table of Contents Page

> Date: 2026-11-29
> Previous: [User Requirement: In-Place Replacement for the Table of Contents Page](20261128-User%20Defined%20-%20In-place%20Replacement%20on%20the%20Catalog%20Page.md) (Step R4 "Default Behavior"),
> [R1: In-Place Rendering of the Table of Contents](20261129-R1%20-%20In-place%20replacement%20of%20the%20table%20of%20contents%20rendering.md), [R2: Context-Aware Agent](20261128-R2%20-%20Context-Aware%20Agent.md).

## What the User Said

Asked, "What is meant by 'in-place replacement'?" After an explanation (the entire page remains unchanged, only the English text of each title is removed and replaced with Chinese text at the same starting point and baseline; chapter numbers, bullet points, page numbers, headers, and indentation remain unchanged; compared to the current full re-layout), the user said, "I want in-place replacement."

## What Was Changed

- The default value of the `rendering` parameter `toc_mode` has been changed from `reflow` to `replace` (in `foundation/config/layout.py`, `DEFAULT_TOC_MODE`; the default for all three `rendering` specifications follows this).
- The default and unrecognized values are `replace`; explicitly setting `reflow` reverts to the old full re-layout with page number re-drawing.
- Pages that cannot be in-place replaced (due to unrecognized entries, inability to clean the text, or insufficient space) will still revert to `reflow`, so it will not be worse than before.
- The Rust backend does not require any changes to this parameter; the job parameters, contracts, and frontend do not need to be modified. User selection will be added later with a job parameter.

## What Was Not Changed

- The step involving the context-aware model (`RETAINPDF_TOC_CONTEXT`) remains disabled by default: the user only specified in-place replacement, not model adjustment for each book. R3 has been empirically tested and corrected, but the actual results have not been confirmed.
- Already formatted books will not change automatically: the new default will only be applied when re-rendering (or when a reader triggers a re-layout).
