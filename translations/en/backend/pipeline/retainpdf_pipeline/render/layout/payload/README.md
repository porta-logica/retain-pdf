> English translation of [backend/pipeline/retainpdf_pipeline/render/layout/payload/README.md](../../../../../../../../backend/pipeline/retainpdf_pipeline/render/layout/payload/README.md). The Chinese original is authoritative.

# Payload Layout Policies

`body_pipeline.py` serves as the orchestration layer for body text layout. It should only contain a list of stages. It depends on `body_policy_facade`, not on individual helper modules.

Policy Boundaries:

- `body_common.py`: Contains shared body-context predicates and geometry helpers.
- `body_policy_facade.py`: Provides a stable stage API that is consumed by `body_pipeline.py`.
- `body_font_dense_policy.py`: Handles dense body text formatting, forced alignment, and growth of underfilled body sections.
- `body_font_inheritance_policy.py`: Manages font inheritance for short body lines from anchors in the same column.
- `body_font_unify_policy.py`: Unifies similar fonts within the same column.
- `body_font_harmonize_policy.py`: Harmonizes font sizes and leading (line spacing) for long body paragraphs.
- `body_font_policy.py`: Provides a stable facade for body font-related stages. The pipeline code imports this facade, allowing individual font files to be modified without changing the orchestration.
- `body_leading_policy.py`: Handles body leading (space between lines) and line spacing decisions.
- `body_fit_policy.py`: Manages Typst fit budget decisions, including relaxed height for short body text blocks.
- `body_smoothing_policy.py`: Handles smoothing of adjacent body text pairs.

New rendering rules should be placed in the most specific policy module that governs the field being modified, and then exposed through `body_policy_facade.py` if the pipeline needs to execute them. Avoid adding layout rules directly to `body_pipeline.py`, and avoid having the pipeline import individual helper modules directly.