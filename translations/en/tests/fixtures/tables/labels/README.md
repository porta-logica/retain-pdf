> English translation of [tests/fixtures/tables/labels/README.md](../../../../../../tests/fixtures/tables/labels/README.md). The Chinese original is authoritative.

# Standard Answer Key for Table Evaluation Sets

Each table is stored in a file named `<sample PDF filename without .pdf>-p<original page number (3 digits)>-t<table number on the page>.json`, for example, `d3cs00837a-69p-p011-t2.json`.
The table number on the page: Count from top to bottom (from left to right for tables at the same height), starting from 1.

The standard answer is based on the original PDF document and does not copy any OCR output (the structural differences between the two OCR systems are significant). The OCR records (`../ocr/*.tables.json`) are only used to locate the tables.

## Format: `table_label.v1`

```json
{
  "label_version": "table_label.v1",
  "label_id": "d3cs00837a-69p-p011-t2",
  "fixture": "d3cs00837a-69p.pdf",
  "source_page": 11,
  "bbox_pt": [x0, y0, x1, y1],
  "source_kind": "text_layer",
  "caption": "Table 2 ...",
  "footnotes": ["a Determined by ...", "b ..."],
  "rows": [
    [
      {"text": "Entry", "rowspan": 1, "colspan": 1, "role": "header", "action": "translate", "reference": "序号"},
      {"text": "Yield<sup>a</sup> (%)", "rowspan": 1, "colspan": 1, "role": "header", "action": "translate", "reference": "产率<sup>a</sup> (%)"}
    ],
    [
      {"text": "1", "rowspan": 1, "colspan": 1, "role": "data", "action": "keep", "reference": null},
      {"text": "92", "rowspan": 1, "colspan": 1, "role": "data", "action": "keep", "reference": null}
    ]
  ],
  "tags": ["superscript_markers", "units_in_header"],
  "notes": ""
}
```

- `bbox_pt`: The bounding box of the table body (excluding the title and footnotes) in PDF points, with the top-left corner as the origin, and according to the display orientation of the page.
- `source_kind`: `text_layer` (contains a text layer), `vector_paths` (characters converted to vector paths), or `image` (the table is an image).
- `rows`:  The table is described row by row.  Cells that are merged should **not** be repeated (just like in HTML `rowspan`/`colspan`).
- `text`:  The original text, **copied exactly from the PDF text layer**, without any changes; superscripts and subscripts are written as `<sup>…</sup>` and `<sub>…</sub>`, respectively; line breaks within a cell are represented by a single space. If there is no text layer, copy from the image.
- `role`: `header` (table header, including multi-level headers), `stub` (row label, usually the first column), `data`, or `empty`.
- `action`: `translate` or `keep`.
  - `keep`: Numbers and numbers with units, pure units, plus/minus signs and percentage signs, chemical formulas (e.g., `CH2Cl2`), sample or compound identifiers (e.g., `SB-3`, `1a`), reference numbers (e.g., `[12]`, `ref. 5`), DOIs and URLs, blank cells, abbreviations defined in the footnotes (e.g., `THF`, `n.d.`), and proprietary abbreviations for names and methods.
  - `translate`: Ordinary words and descriptive text in the headers and row labels.  Units in the headers are preserved (e.g., `Temperature (°C)` → `温度 (°C)`).
  - If you are unsure (e.g., `Control`), follow the conventions of academic Chinese and provide an explanation in the `notes` field.
  - For reaction conditions (checked on 2026-11-12, standardized): Abbreviations are kept as is (e.g., `rt`, `equiv`, `h`, `min`, `°C`, reagent abbreviations); if a cell contains ordinary English words (e.g., `reflux`, `overnight`, `to`), then `translate` is used, and the translation only applies to these words (e.g., `reflux, 14 h` → `回流, 14 h`), while the abbreviations remain the same.
  - If the text layer uses symbol fonts to represent characters (e.g., `°`, `×`, `Δ`, `λ`, `Φ`, which appear as gibberish when extracted), the `text` field should contain the correct character as displayed on the page, and an explanation should be provided in the `notes` field.
- `reference`: For cells marked with `translate`, provide the corresponding Chinese translation (using standard academic terminology; chemical reagents should follow Chinese conventions: `toluene` → `甲苯`);  For cells marked with `keep`, the `reference` field should be `null`.
- `tags` (mark all that apply): `spanning_cells`, `multi_level_header`, `superscript_markers`, `units_in_header`, `chemical_formulas`, `inline_math`, `narrow_columns`, `long_table`, `continued_table`, `rotated`, `image_table`, `vector_text`.
- `notes`:  Record any places where the OCR system made obvious errors or where you were unsure during annotation.