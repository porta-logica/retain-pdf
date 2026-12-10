> English translation of [docs/ops/planning/toc-agent/20261129-用户定：目录默认原位替换.md](../../../../../../docs/ops/planning/toc-agent/20261129-用户定：目录默认原位替换.md). The Chinese original is authoritative.

# User Preference: Default In-Place Replacement for Table of Contents

> Date: 2026-11-29
> Previous: [User Preference: In-Place Replacement for Table of Contents](20261128-User%20Defined%20-%20In-place%20Replacement%20of%20Catalog%20Pages.md) (Step R4 "Default In-Place"),
> [R1: In-Place Rendering of Table of Contents](20261129-R1%20-%20In-place%20-rendering-rendering--rendering-%20of%20the%20table%20of%20contents.md), [R2: Context-Aware Agent](20261128-R2%20-%20Context-Aware%20Agents.md).

## User Feedback

When asked "What is meant by in-place replacement?", after receiving the explanation (the entire page remains unchanged, only the English text of each title is replaced with Chinese text, written from the same starting point and baseline; chapter numbers, bullets, page numbers, headers, and indentation remain unchanged; compared to the current full re-layout), the user said: "I want in-place."

## Changes Made

- The default value of the `toc_mode` parameter has been changed from `reflow` to `replace` (in `foundation/config/layout.py`, affecting the default for all three rendering specifications).
- The default value for unrecognized values is also `replace`. Explicitly setting it to `reflow` will revert to the old full re-layout behavior, including page number adjustments.
- If in-place replacement is not possible (e.g., due to unrecognized entries, inability to remove English text, or insufficient space), the system will revert to `reflow` mode, so it will not be worse than before.
- The Rust backend does not require any changes to this parameter. The job parameters, contracts, and frontend do not need to be modified. In the future, we will add a job parameter to allow users to choose this option.

## No Changes Made

- The step related to the context-aware model (`RETAINPDF_TOC_CONTEXT`) remains disabled by default: The user only specified in-place replacement, not model adjustment for each book. The actual results of the corrected R3 have not yet been confirmed.
- Books that have already been rendered will not change automatically: They will only be rendered according to the new default when re-rendering (or when the reader triggers a re-render).
