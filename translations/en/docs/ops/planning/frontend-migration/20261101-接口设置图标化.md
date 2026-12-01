> English translation of [docs/ops/planning/frontend-migration/20261101-接口设置图标化.md](../../../../../../docs/ops/planning/frontend-migration/20261101-接口设置图标化.md). The Chinese original is authoritative.

# "Interface Settings" - More Use of Icons

2026-11-01. User: "I think the 'Interface Settings' section on the frontend needs to be reorganized, and more icons should be used to improve the UI."

## What was changed

- **OCR Service Providers:** The dropdown menu on the right side of the card has been replaced with a row of icon cards (PaddleOCR, MinerU, GLM-OCR).
  GLM-OCR uses the ZhiPu logo (using the same file as the translation of "ZhiPu"). The other two providers do not have logo files, so line icons are used.  Tooltips provide further information.
- **Agent Running Modes:** The dropdown menu has been replaced with the same icon cards, with short names displayed on the cards (Markdown Search / OpenAI Compatible / FX Gateway). The full names are displayed in the tooltips.
- **Confirmation Actions:**  The original two cards have been replaced with a single component, maintaining a consistent appearance in all three locations. The outer border has been removed.
- **Small Icons Added Before Field Names:**  Icons have been added before the field names for: Service, Address, Model, Key, Concurrency, Protocol, and Reasoning Depth.
- The "OpenAI Compatible" label on the card header has been removed: The "Interface Protocol" selection can also choose Anthropic, making this label inaccurate.
- For narrow screens (≤560px), the icon cards have been redesigned with the icon above the name and the name below, preventing text truncation.

## How it was implemented

- `credentials/ui/ChoiceTiles.tsx`:  A `SegmentedControl` (radiogroup, with arrow keys to change options) has been wrapped around the existing code, only changing the appearance.
- `credentials/ui/FieldLabel.tsx`:  This file combines the field name with the small icon.
- The ID of the OCR service provider cards remains `browser-ocr-provider-select` and is attached to the outer frame. Each card has a `data-ocr-provider-option` attribute.
  The Agent Mode cards have a `data-agent-mode` attribute. These attributes are used for testing.
- The logos are black (the `currentColor` property within the `img` tag can only be black). The background of the small logo area remains white, ensuring visibility in both the selected and dark theme states.

## What was not changed

- The "Interface Protocol" and "Reasoning Depth" fields remain as native dropdown menus: Their values are directly read and written by the credentials domain (e.g., `translationProtocolSelect.value`).  Converting these to use the new card component would require changes to the state management, which will be addressed in a later iteration.
- The save and detection processes and related text have not been modified.