> English translation of [docs/ops/planning/body-typesetting/20261123-行内粗体暂缓.md](../../../../../../docs/ops/planning/body-typesetting/20261123-行内粗体暂缓.md). The Chinese original is authoritative.

# Bold Formatting Issue (Temporary Hold)

2026-11-23. In the "Structure" section of the Level 4 formatting checklist, it was noted that "bold formatting for section headings and figure captions is missing." After reviewing the source, the user has decided to postpone this issue ("Let's not worry about this part for now").

## Findings

- The original PDF text layer already contains bold formatting (indicated by font properties): Electromagnetism has 644 bold figure captions and 154 paragraphs that begin with bold text ("Figure 8.32," "Example (…)"). Computational Chemistry has 241 bold figure captions and 222 paragraphs that begin with bold text.
- The OCR visual model *can* apply bold formatting, but it has done so very rarely in these two books: In Electromagnetism, the 75 instances of `**…**` are almost exclusively in the table of contents (`**4.1**`). There are zero instances in Computational Chemistry.
- Most instances of `**` in the original text are actually difficulty stars at the end of exercise titles (586 times in Electromagnetism), not intended to be bold.
- The translation model preserves the `**` from the original text (Electromagnetism: 470 → 420, 89% retention) and can correctly map bold formatting to the corresponding positions in the translated text ("Example (Charges in cavities)" → "例（空腔中的电荷）").
- The engine processes text in blocks, meaning it can only apply either regular or bold formatting to an entire block (measurement, line breaks, and output all select text by block). Mixing different formatting within a single paragraph requires breaking the line and adjusting the output.

## Proposed Solution (When Implementation Resumes)

1. **Original Bold Formatting:** For text layers, extract the bold formatting from the beginning of paragraphs and convert it to `**…**` before translation. For scanned documents, rely on the OCR model to apply bold formatting. Distinguish between difficulty stars and intended bold formatting.
2. **Translation Prompt:** The translation prompt should be updated to explicitly instruct the model to preserve `**…**` (this requires re-recording snapshots; the change will only apply to new translations. Previously translated books will need to be re-translated).
3. **Engine Update:** The engine needs to be updated to support mixing different formatting within a single paragraph.
4. **Cost-Saving Measure:** The formatting for figure captions ("Figure 8.32" → "图 8.32") is consistent and can be handled without the translation model. During rendering, simply apply bold formatting to the "图 X.X" prefix. This change will automatically apply to previously translated books when re-rendered.