> English translation of [docs/reference/icon-design/ICON_BRIEF.md](../../../../../docs/reference/icon-design/ICON_BRIEF.md). The Chinese original is authoritative.

# RetainPDF Icon / Animation Requirements

**Purpose:** To provide you (or the designer) with a list of icons; the product will gradually replace existing Lucide wireframe SVGs and inline paths.
**Date:** 2026-07-21
**Style Reference:** Lightweight, readable, product-focused, inspired by Apple / academic tools – **thin lines, rounded corners, minimal decoration**. The main color should follow the UI (`currentColor`), and avoid using large, solid color blocks on a black background.

---

## 1. Delivery Agreement (Please follow this list)

### 1.1 Static Icons (UI Wireframe Icons)

| Item | Requirements |
|----|------|
| Format | **SVG** preferred (vector); you can also include 24/48/96 PNG previews. |
| Canvas | **24x24** viewBox (consistent); important entry points may have **32x32 / 48x48** variants. |
| Stroke | Recommended **1.6–2.0** visual thickness, rounded line caps. |
| Color | **Monochrome**, use `currentColor` / `#000` for the stroke, as we will change the color in CSS. |
| Margin | Leave approximately **2px** of space around the graphics to avoid clipping. |
| Naming | Lowercase kebab-case, see filenames below. |
| Placement | Once completed, place them in the `deliverables/` directory (you can create it) of this directory, for example: `docs/reference/icon-design/deliverables/nav-library.svg`. |

### 1.2 Animated Icons (Optional, Bonus Points)

| Item | Requirements |
|----|------|
| Format | **Lottie JSON** (preferred, the project already has lottie-web) or **APNG / short-loop WebM**. |
| Duration | Loop **1–2s**; processing indicators can be longer. |
| Size | Export at **64x64 or 128x128**, with a transparent background. |
| Naming | `anim-<purpose>.json`, e.g., `anim-processing.json`. |
| Note | Avoid excessive particles; they will be displayed very small in state cards. |

### 1.3 Existing Animations (Can be replaced, no need to re-create what's not on this list)

Existing Lottie files are located in `frontend/src/assets/animations/`:

| File | Purpose (Stage) |
|------|------------------|
| `pdf_upload_Lottie.json` | Upload |
| `ocr_Lottie.json` | OCR |
| `deepseek_lottie.json` | Translation (Model) |
| `typst_rendering.json` | Typesetting / Rendering |
| `pdf_download_Lottie.json` | Download / Export |

If you want "better animations," prioritize replacing these 5 + the **P0 animations** listed below.

---

## 2. Priority Overview

| Priority | Description |
|--------|------|
| **P0** | Must see daily: Top bar tabs, bottom bar, reader mode/close/FAB, card state badges. |
| **P1** | Shelf operations, toolbar, empty states, settings entry. |
| **P2** | Toast / general dialog close, detail decorations. |

---

## 3. P0 — Must be done first (Navigation + Reader)

### 3.1 Homepage Top Bar Tabs (Group of three, style must be consistent)

| File Name Suggestion | Semantics | UI Text | Current Appearance | Size Scenarios |
|------------|------|----------|--------------|----------|
| `nav-library.svg` | Library / Shelf | Library | Stack of books | 16–18px inline |
| `nav-collections.svg` | Collections / Folder Stack | Collections | Stack of folders | Same as above |
| `nav-favorites.svg` | Favorites / Bookmarks | Favorites | Bookmark | Same as above |

**Design Tip:** These three should be placed within a white pill shape; the selected state should change to a white outline. **Please ensure it remains visible on a dark background.**

### 3.2 Homepage Bottom Bar

| File Name | Semantics | Text | Current |
|--------|------|------|------|
| `action-add-pdf.svg` | Add / Upload PDF | Add PDF | Bold **+** |
| `action-settings.svg` | Settings | Settings | Gear |

Optional: `action-search.svg` (decoration for the search box, currently a plain input field).

### 3.3 Reader Top Bar Modes (Group of three)

| File Name | Semantics | Text | Current Lucide |
|--------|------|------|-------------|
| `reader-mode-source.svg` | Original Single Column | Original | FileText |
| `reader-mode-translated.svg` | Translated Single Column | Translated | Languages |
| `reader-mode-compare.svg` | Side-by-Side Comparison | Comparison | Columns2 |

### 3.4 Reader Actions

| File Name | Semantics | Text / Scenario | Current |
|--------|------|-------------|------|
| `reader-close.svg` | Close / Return to Homepage | Close | X |
| `reader-fab.svg` | Floating Action Button (Main Icon) | Action Menu | Menu icon / dotted pattern are also acceptable. |
| `reader-notes.svg` | Notes List | Notes | StickyNote |
| `reader-download.svg` | Download | Download | Download |
| `reader-download-source.svg` | Download Original PDF | Original | FileText |
| `reader-download-translated.svg` | Download Translated PDF | Translated | Languages |
| `reader-download-compare.svg` | Download Comparison PDF | Comparison | Columns2 |
| `reader-note-add.svg` | Add Note to Selection | Add Note | StickyNote |
| `reader-shortcuts.svg` | Keyboard Shortcuts | Shortcuts | Keyboard |

### 3.5 Shelf Card State Badges (Small, 11–14px)

| File Name | Semantics | Status Text Direction | Current Key |
|--------|------|--------------|----------|
| `badge-archive.svg` | Archived / Not Translated | Archived | archive |
| `badge-translated.svg` | Translated | Translated | languages |
| `badge-processing.svg` | Processing | Processing | loader (can rotate) |
| `badge-failed.svg` | Failed | Failed | alert |
| `badge-queued.svg` | Queued | Queued | clock |

**Animation Priority:** `anim-badge-processing.json` (replaces the CSS spin loader).

---

## 4. P1 — Shelf and Empty States

| File Name | Semantics | Appearance Location |
|--------|------|----------|
| `shelf-continue-book.svg` | Continue Reading Placeholder | Continue Reading Bar |
| `shelf-empty-favorites.svg` | No Favorites Yet | Empty Favorites Tab |
| `shelf-empty-collection.svg` | Empty Collection | Empty Collection Cover Stack |
| `shelf-view-grid.svg` | Grid View | Toolbar |
| `shelf-view-list.svg` | List View | Toolbar |
| `shelf-batch-select.svg` | Batch Select | Toolbar |
| `shelf-batch-delete.svg` | Batch Delete | Batch Bar |
| `shelf-batch-collection.svg` | Add to Collection | Batch Bar |
| `book-read.svg` | Read Original / Eye | List Row, Details |
| `book-compare.svg` | Compare Reading | Card Actions |
| `book-translate.svg` | Translate | Details / Card |
| `book-cover-fallback.svg` | No Cover Placeholder | Card Cover |
| `upload-lock.svg` | Not Authenticated | Upload Area |
| `collection-manage.svg` | Manage Collection | Collection Card Gear |

### Settings Center (Three Columns)

| File Name | Semantics |
|--------|------|
| `settings-api.svg` | API / Credentials |
| `settings-glossary.svg` | Glossary |
| `settings-about.svg` | About / Update |

---

## 5. P2 — System and Feedback

| File Name | Semantics | Current |
|--------|------|------|
| `toast-success.svg` | Success | CircleCheck |
| `toast-info.svg` | Info | Info |
| `toast-warning.svg` | Warning | TriangleAlert |
| `toast-error.svg` | Error | OctagonX |
| `toast-loading.svg` | Loading (can be animated) | Loader2 spin |
| `dialog-close.svg` | Close Dialog | X |

---

## 6. Recommended "Animations" List

If time is limited, only create these animations:

| File Name | Scenario | Description |
|--------|------|------|
| `anim-processing.json` | Card Processing / State Card | Gentle rotation or progress ring, can loop. |
| `anim-upload.json` | Uploading | Can replace `pdf_upload_Lottie.json`. |
| `anim-ocr.json` | OCR Stage | Can replace `ocr_Lottie.json`. |
| `anim-translate.json` | Translation Stage | Can replace `deepseek_lottie.json`. |
| `anim-render.json` | Rendering Stage | Can replace `typst_rendering.json`. |
| `anim-download.json` | Download Complete/In Progress | Can replace `pdf_download_Lottie.json`. |
| `anim-empty-favorites.json` (Optional) | Empty Favorites | Subtle movement, don't make it too noisy. |

---

## 7. Visual Consistency Suggestions

1. **Consistent Stroke Width:** Use a consistent stroke width (e.g., 24px canvas, similar stroke) throughout the entire website.
2. **Semantic Shape Grouping:**
   - Book / Page: Rounded rectangle + fold.
   - Translation: Letter "T" or a speech bubble with two characters.
   - Comparison: Two columns.
   - Favorites: Bookmark (avoid using a heart, which can be confused with "like").
3. **UI Should Handle Colors:** The icons themselves should be monochrome; use the background color of the outer badge to indicate success/failure.
4. **Animation Restraint:** Avoid flickering in reading scenarios; we will disable animations for users who have enabled "reduced motion," so please ensure the static frames are clear.

---

## 8. Delivery Directory Structure (Please place files here)

```
docs/reference/icon-design/
  ICON_BRIEF.md          ← This document
  deliverables/
    svg/
      nav-library.svg
      nav-collections.svg
      ...
    lottie/
      anim-processing.json
      ...
    preview/             ← Optional: Create a combined PNG/PDF overview for review.
```

Once completed, let me know that the files are in place so I can move them to `frontend/src/assets/icons/` and replace the Lucide/inline SVGs in the code.

---

## 9. Minimum Viable Package (If you only want to create 12 icons)

Prioritized by product exposure, **start by creating these 12:**

1. `nav-library`
2. `nav-collections`
3. `nav-favorites`
4. `action-add-pdf`
5. `action-settings`
6. `reader-mode-source`
7. `reader-mode-translated`
8. `reader-mode-compare`
9. `reader-close`
10. `reader-notes`
11. `badge-processing` (+ optionally `anim-processing`)
12. `badge-translated`

The remaining icons can be created in a second batch.

---

## 10. Code Side Status (For your reference, no need to change)

- Reader: Primarily uses `lucide-react` (ModeTabs / Fab / Close / Selection).
- Homepage: Primarily uses inline `<svg>` (TopTabs / BottomBar / Badge / Toolbar).
- Brand: `frontend/src/assets/RetainPDF-logo.svg` (Logo is separate and not part of this list).
- Existing Animations: See §1.3.

If you have any questions, you can add a `notes.md` file next to the `deliverables/` directory to provide naming conventions or variations.