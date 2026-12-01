> English translation of [frontend/web/decor/jiangnan/ASSETS.md](../../../../../../frontend/web/decor/jiangnan/ASSETS.md). The Chinese original is authoritative.

# "素纸 · 江南" Decoration Pack - Asset Generation Guidelines

> This document is for **AI-generated tools (text-to-image / text-to-3D) users and subsequent implementers** outlining the asset specifications.
>
> Generated assets replace the corresponding files in this directory; no code changes are required. New layers require modifications to the `manifest.json` file (refer to the contract at `docs/core/frontend/web/theme-system/DECOR_PACKS.md` for the format).
>
> The three SVG files in this directory are hand-drawn vector graphics (SVG format is permitted). If you switch to text-to-image generation later, replace them with webp files generated using the prompts below.

---

## 1. Overall Theme (Applies to All Assets)

**Concept:** Jiangnan gardens, misty mountains, plain paper, scholar's study. Restrained, minimalist, low saturation.
**Prohibited:** High saturation colors, hard-edged cartoon outlines, cyberpunk/modern elements, cluttered compositions.

Color palettes must be derived from the theme tokens (colors can be hardcoded within the assets, but their hues must fall within the defined set):

| Token         | Value      | Purpose                                  |
|---------------|------------|------------------------------------------|
| `--paper`      | `#fbfaf8`  | Highlights / Whitespace                  |
| `--bg`         | `#f1f0ed`  | Background                               |
| `--accent`     | `#2a5f57`  | Bamboo, deep parts of mountains (use lighter shades) |
| `--ink`        | `#1b1b1d`  | Accents only; avoid large areas          |
| `--danger` (family) | `#c23b32` → `#b0493f` (placeholder) | Seals/Embellishments only             |

**Contrast Threshold:** All decorations must be placed behind functional UI elements. The functional panel should be approximately 88% opaque, resembling paper.
The overall brightness of the background assets must be ≥ `#dde2dd` (a misty effect). Otherwise, the panel may appear dirty when rendered.

## 2. General Technical Specifications (Contract Requirements - Failure to comply will result in rejection)

- Format: `webp` (preferred) / `png` / `svg` / `avif`; **Props must have transparent backgrounds.**
- Single file size ≤ **512 KB** (`IMAGE_BUDGET_KB`, true value in `contract.ts`)
- Color space: sRGB; Bitmaps should be output according to the "Output Dimensions" table (includes 2x resolution)
- Filenames must match the `src` attribute in `manifest.json`; Replacement = Overwriting with the same filename.

## 3. Asset-Specific Specifications + Generation Prompts

### 3.1 `bg.svg` → Recommended: Replace with `bg.webp` (Full-width background)

- Output: **3200×1800** (16:9, `object-fit: cover`, crop sides on narrow screens)
- Composition Constraint: **Upper 60% should be predominantly blank** (sky/mist, functional panel placed here);
  Mountains should be concentrated in the **bottom 1/3**; the darkest areas in the corners should not be darker than `#93aa9d`.
- Prompt:
  > A Jiangnan landscape painting in a watercolor style, with morning mist, in shades of gray-blue (#93aa9d to #f1f0ed).
  > The mountain range should have three overlapping layers, transitioning from light to dark. The upper two-thirds of the image should be empty, representing mist. Minimalist composition, low saturation, no people or buildings, horizontal format 16:9.

### 3.2 `bamboo.svg` → `bamboo.webp` (Left-bottom Bamboo Branches)

- Output: **600×840** (5:7 vertical format, transparent background)
- Composition Constraint: The main subject should **grow along the left and bottom edges** (the slot is anchored in the bottom-left corner of the screen),
  leaving transparent space on the right and top sides. 2-3 bamboo stalks + a few leaves; avoid density.
- Prompt:
  > Two or three bamboo stalks emerging diagonally from the bottom-left corner of the image, in a watercolor style, in shades of green (#4c7466, #5d8273).
  > Sparse and airy composition, a few clusters of leaves, transparent background, Chinese painting, subtle quality.

### 3.3 `seal.svg` → `bamboo.webp` (Right-bottom Seal/Stamp)

- Output: **280×280** (square, transparent background)
- Composition Constraint: The seal should occupy 85% of the image, slightly tilted 2-3° for a more natural appearance.
- Prompt:
  > A vermilion seal stamp, in a seal script style, in a dark red color (#b0493f), with a square shape and rounded corners.
  > The inscription can be "藏书" (collection of books) or an abstract seal pattern. The edges should have a subtle, handmade feel with slight imperfections, transparent background.

### 3.4 Quote (Text) - Not an Image Asset

Vertical text is rendered directly by the stage (modify the `quote.text` attribute in `manifest.json`);
**Do not** generate text as an image. The current text is: "書藏萬卷 / 心遊千載" ("Ten thousand volumes in the library / A thousand years in the heart").

## 4. Empty Anchor Points (For Adding New Assets)

Add a new line with `{ "type": "image", "slot": "<id>", "src": "<filename>" }` in the `manifest` file:

| Slot            | Screen Position          | Recommended Output | Suitable Content                               |
|-----------------|--------------------------|--------------------|------------------------------------------------|
| `hero`          | Top banner area (original "Continue Reading" area) | 440×520, transparent | Figure reading (concept art of a girl/boy)      |
| `left-top` / `right-top` | Top left/right corners    | 560×720, transparent | Hanging branches, lanterns, birds                |
| `top-center`     | Above the navigation     | 1040×220, transparent | Arched embellishments, butterflies                |
| `edge-left` / `edge-right` | Along the edges (only layer that floats above the UI) | 280×1920, transparent | Branches peeking out from behind the panel — **must be extremely sparse, with 80% of the area left empty** |

## 5. 3D Assets (Enabled after Three.js integration, specifications outlined below)

- Format: `.glb`
- **Must be compressed with Draco + KTX2 to ≤ 2 MB and ≤ 50,000 triangles** (`IMAGE_BUDGET_KB`, true value in `contract.ts`)
- Animations should be embedded and named in the manifest file as `idleClip` (looping idle animation) and `clickClip` (one-time click animation).
- **Must include a corresponding fallback image** (mandatory `fallback` attribute in the manifest) — This image is used for the stage/low-end devices/reduced-motion rendering, so it must meet the quality standards of the 2D assets above.
- Pipeline: AI generation → `gltf-transform optimize` → Budget check → Ingestion.

## 6. Acceptance (Run after replacing or adding assets)

```bash
cd frontend/web
# Manifest contract + stage plan (after adding new layers or modifying manifest)
node --import ./tests/helpers/register-jsx.mjs --test tests/decor-stage.test.mjs
# File size limit (512KB)
find decor/jiangnan -type f \( -name '*.webp' -o -name '*.png' -o -name '*.svg' -o -name '*.avif' \) -size +512k
# ↑ Output indicates files exceeding the limit; compress and re-ingest.
```

Browser Inspection: Switch to the "素纸" theme and verify that the background does not obscure the text on the functional panel, even on narrow screens (<1100px).