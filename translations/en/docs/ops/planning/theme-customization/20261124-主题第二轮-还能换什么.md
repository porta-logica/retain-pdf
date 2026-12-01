> English translation of [docs/ops/planning/theme-customization/20261124-主题第二轮-还能换什么.md](../../../../../../docs/ops/planning/theme-customization/20261124-主题第二轮-还能换什么.md). The Chinese original is authoritative.

# Round 2: What Else Can Be Customized?

2026-11-24. Following the completion of the "Zhu Sha Hand-Painted" skin, the user requested: "Changing only the background image isn't enough. Let's see what else can be customized."

This document outlines the findings from research into 5 areas: agent avatars, illustrations, animations, fonts, layout, and decorative elements.  The conclusions and proposed changes are detailed below.  See [20261124-主题完全可自定义.md] for the initial proposal.

## Research Findings

| # | Customizable Element | Current Status (Key Issues) | Proposed Changes |
|---|---|---|---|
| 1 | Minor UI elements: cards in the details panel, tabs, file pages, progress bar cards; input fields and cards in settings | Hardcoded values for `--line` and `--ui-radius-*`; the global `input/textarea/select` elements in the web interface (`web/src/styles/components.css`) do not use `--field-*`; the details panel tabs use `!important`. | Small, purely stylistic changes. |
| 2 | Small Details: text selection color, scrollbars, focus outlines, checkbox colors, cursor | No `::selection`, scrollbar rules, or custom cursor implemented site-wide; focus outlines are inconsistently styled. | Small. |
| 3 | Universal Decorative Elements: applying theme-specific images to UI elements (title seals, corner flourishes on pop-ups, bottom/top bar accents, book card borders, reader bar ends, empty state illustrations, cover placeholders) | Currently, only "mojia" uses hardcoded theme IDs for decorative elements (`mojia-ornaments.css`, inline base64); other decorative elements are implemented separately. | Medium. |
| 4 | Empty State Illustrations, Cover Placeholders | Empty state illustrations use hardcoded instrument icons; cover placeholders are a gray "PDF" graphic. | Small (falls under item 3). |
| 5 | Theme Fonts: using theme-specific fonts for titles and adjusting character spacing and shadows. | No `@font-face` declarations site-wide; only system fonts are used. Character spacing and weight are hardcoded in `base.css`. | Small to Medium. |
| 6 | Animation Style: bounce, fade-in, button press feedback; decorative layer animations, click/hover reactions | Only 3 easing functions are available; most transitions are hardcoded (approximately 96 instances); the decorative layer only has parallax and click-to-reveal animations. | Medium. |
| 7 | Character Images: changing character images based on state/time. | Each character currently has only one image. | Medium. |
| 8 | Layout: bookshelf (shelf rows, cover tilt, book thickness), bottom sidebar, title banner, reader page paper texture, density. | The grid is flat (no "rows"), but drawing a segment of a shelf for each card can create the appearance of rows; PDF page slots lack shadows and borders; no density variable. | Medium to Large. |
| 9 | Complete Icon Set, Sound Effects | Approximately 124 Lucide icons + 50 hand-drawn SVGs, but no mapping table; no sound effects are implemented in the frontend. | Large. |

Additionally, the theme will be packaged into a folder for import and export (including variables, images, fonts, and decorative elements). A draft of the format and import security checks is included in the research findings, and will be implemented separately.

## Implementation Phases

* **Phase 1 (This Phase):** 1. Fix minor UI issues, 2. Implement small detail customizations, 3. Implement universal decorative elements (including refactoring "mojia" decorative elements to use a common approach), 5. Implement theme fonts (using "Zhu Sha Hand-Painted" as a template and using the OFL-licensed "Hua Wu Wen Kai" font for the title), and 8. Implement bookshelf and reader page paper texture effects.  "Zhu Sha Hand-Painted" will be used as a baseline.
* **Phase 2:** 4. Implement empty state illustrations and cover placeholders (requiring user-provided images), 6. Implement animation style customizations, 7. Implement character image changes based on state/time.
* **Future:** 9. Implement a complete icon set and sound effects; Implement theme import/export functionality.

## Agreements for Phase 1

* All new variables will follow the three-layer structure of the initial proposal: use current values if a value is not specified, ensuring that existing skins appear unchanged (pixel-by-pixel comparison screenshots will be used).
* New variables will be registered in `frontend/packages/ui/src/theme/shape-tokens/`: a new module named `details` for small details (prefix `--selection-`, `--scrollbar-`, `--focus-`, `--cursor-`, `--check-`); reader page paper texture will be added to the reader module (`--reader-sheet-`); bookshelf will be added to the book card module (`--shelf-`); cards and tabs in the details panel will be added to the panel module (`--detail-`).
* **Decorative Elements:** Place `<span class="theme-ornament" data-ornament="<name>" aria-hidden="true">` within components.  If no image is specified, the element will not be displayed or take up space. The image is declared in the `ornaments` field of the decorative element manifest (`{"name": {"src": "relative path", …}}`), and at runtime, this is compiled into a CSS variable `--ornament-<name>`. Users can only specify relative paths within the package and cannot use arbitrary URLs. A whitelist of allowed names will be enforced.
* **Fonts:** Subsetting to include only common characters; woff2 files will be placed in the decorative element directory; the font will only be downloaded when the user selects this skin and the page actually uses the font.