> English translation of [frontend/web/decor/mojia/ASSETS.md](../../../../../../frontend/web/decor/mojia/ASSETS.md). The Chinese original is authoritative.

# "Mojiya" Decor Package - Asset Description

> This document follows the `decor/jiangnan/ASSETS.md` template (see contract details in `docs/core/frontend/web/theme-system/DECOR_PACKS.md`). The assets in this package are the **final versions**:
> The background is a silk-textured image provided by the user. The props consist of 10 transparent PNG assets with a "Mojiya" mechanism theme (1254x1254 RGBA), cropped, resized, composited, and compressed using ImageMagick.
> To replace assets, simply overwrite the existing files with the new ones.

---

## 1. Overall Theme (applies to all assets)

**Concept:** Mojiya workshop, bamboo scrolls, bronze mechanisms, rules, and measurement. Orderly, restrained, and understated.
**Prohibited:** High saturation colors, cyberpunk/modern elements, cluttered compositions, and close-up shots of weapons.

Color palette is derived from the CSS tokens (in `frontend/packages/ui/styles/themes/mojia.css`):

| Token        | Value     | Purpose            |
|--------------|-----------|--------------------|
| `--paper`    | `#faf8f1` | Highlights/Negative Space |
| `--bg`       | `#f2efe8` | Background/Prop Fog |
| `--accent`   | `#4c6658` | Primary Emphasis   |
| `--ink`      | `#26221b` | Primary Button Background/Accent |
| `--gold`     | `#8f7442` | Small Accents      |

**Contrast Limit:** The background is placed beneath a ~92% transparent paper panel. The overall brightness must be ≥ `#dde2dd`.

**Placement Rules** (based on manual inspection):

- Objects that are standing or lying down can only be placed at the **bottom anchor point** (so that the bottom of the object touches the bottom edge of the screen).
- The `top` anchor point is only for objects that "fly" (e.g., a wooden kite) – standing objects should use the `top` anchor as a "sticker."
- The `hero` position falls within the banner area of the library panel, and the `top-center` position overlaps with the floating navigation. **Both anchors are disabled.**
- Objects on the same side should be composited into a single image ("group photo") in one slot (one layer). Avoid scattering them like individual stickers in the corners.

## 2. General Technical Specifications (contractually required)

- Format: `webp` (preferred) / `png` / `svg` / `avif`; **Props must have a transparent background.**
- Single file size ≤ **512 KB** (`IMAGE_BUDGET_KB`, contract.ts value)
- Color space: sRGB; File names must match the `src` attribute in `manifest.json`; Replacement is done by overwriting existing files.

## 3. Specific Asset Specifications (current state + reproduction pipeline)

Source material: `墨家透明素材包_10个元素/*.png`. General pre-processing: `magick <material> -trim +repage`.
Common processing steps for props: `-modulate 100,90,100` to reduce saturation + a bottom gradient with the `--bg` color fading in (220px from the bottom, fading to 55%), creating a consistent fog effect with the background; **no hard, ground-based shadows** (shadows on floating objects look unnatural). Compression: `-define webp:alpha-quality=95 -quality 85`.

### 3.1 `bg.webp` (full-screen background, 31 KB)

- Source: **User-provided asset** (silk-textured background with a warm tone, four corner patterns, and light ink distant mountains/gears in the lower corners).
- Original size: 1672x941. Converted directly to webp without further processing.
- Composition naturally meets contract requirements: 60% white space at the top, a light scene at the bottom, and brightness well above the contrast limit.

### 3.2 `kite.webp` (left-top: two wooden kites ← Material 07)

- Output: **560x720** transparent. Main kite: 300 pixels wide (+170, +60, 6° upward angle); secondary kite: 165 pixels wide (+40, +150, 4° downward angle), flying into the upper right corner of the canvas.
- The `left-top` position is the only suitable anchor point for objects that "fly" (the `top-center` position overlaps with the floating navigation, making it unusable).

### 3.3 `master.webp` (right-bottom-fg: "Master" of the mechanisms, single person ← Material 02)

- Output: **600x840** transparent, person is 800 pixels high (95% of the canvas), placed on the right and at the bottom, with a 220px fog gradient at the bottom to create a grounded effect.
- Previously part of a "scholar" group, but now enlarged as a single person based on manual inspection. Placed at the **right-bottom-fg** position (foreground, placed on top of the panel to avoid the hem of the robe being clipped by the panel edge), and includes `clickQuote` with two excerpts from the *Mencius* (click the person to cycle through: "A person who is not strong in will is not intelligent; a person who does not believe in their words does not act accordingly" / "To seek what is beneficial to all and remove what is harmful to all").

### 3.4 `scholar.webp` / `lantern-lock.webp` (backup, not used)

- These two groups (master's desk / mechanism under the lantern) are defined in the git history, but were removed after manual inspection. The files are kept in the repository and can be re-used.

### 3.5 `boy.webp` (backup, not used ← Material 01)

- Output: 440x520 transparent. This was intended for the `hero` position (banner area of the library panel), but the person would be compressed into a "watermark" due to the panel. This layout was abandoned before the asset was added to the repository.

### 3.6 `gear-btn.webp` ("Add" button overlay ← Material 03, manifest `ornaments["bottom-add"]`)

- Output: **128x125** transparent (40px of margin around the button). The gear is cropped tightly, without fog.
- Uses the standard `bottom-add` decorative position (`hideIcon: true` to remove the button icon and the "+" sign, `hover: "rotate"` to rotate 45° on hover). See `docs/core/frontend/web/theme-system/DECOR_PACKS.md` for details on "decorative positions (ornaments)". Previously, this was an inline base64 string in `mojia-ornaments.css` with the theme ID specified, but as of 2026-11-24, it has been migrated to a manifest declaration and directly references this original image.

### 3.7 `tools-btn.webp` ("Settings" button overlay ← Material 06, `ornaments["bottom-settings"]`)

- Output: **128x128** transparent; `hideIcon: true` + `hover: "lift"` (the "Settings = Rules" icon lightly lifts 2px on hover).

### 3.8 `scroll-btn.webp` / `library-btn.webp` (top tab icons ← Material 08 / 11, `ornaments["top-tab-collections"]` / `["top-tab-library"]`)

- Output: Both are **128px** transparent, displayed as 24px icons. Semantics: library = mechanism bookshelf with bamboo scrolls, collections = scroll scrolls.
- `fav-btn.webp` (Material 12) was intended for the favorites tab, but that tab no longer exists. The image is kept as a backup.
- **Note:** Materials 11 and 12 are RGB images with a white background (not RGBA) and must be cropped before being added to the repository: `-alpha set -fuzz 9% -fill none -floodfill +2+2 white` (one instance in each corner); the first 10 materials are transparent and can be cropped directly using `-trim`.

### 3.9 Quote (not an image asset)

Vertical text is rendered directly by the stage. The current text is: "Love each other / Benefit each other" (*Mencius: Universal Love*).

## 4. Unused Anchor Points

| Slot             | Status      | Reason                                                                 |
|------------------|-------------|------------------------------------------------------------------------|
| `hero` / `top-center` | **Disabled** | Located within the function panel/floating navigation. See §1.      |
| Bottom center (both sides) | **Disabled** | The full-height library panel occupies the entire bottom: the mid area is obscured and the foreground area looks like a sticker.  Registered as `bottom-center` (for the gear core) but rejected after manual inspection. |
| `right-top`       | Empty       | The quote banner already occupies the upper right corner.                 |
| `edge-left` / `edge-right` | Empty        | The foreground area is already occupied; any additions must be very sparse, with 80% of the area left empty. |

Material 05 (crossbow) / 09 (city wall): The user-provided background already includes a distant view, so the silhouette approach was abandoned. The original images are kept for potential future use in 3D models or other themes. Material 03 (gear) has been repurposed as the "Add" button overlay (see §3.6).

## 5. Acceptance (must be run after replacing or adding assets)

```bash
cd frontend/web
node --import ./tests/helpers/register-jsx.mjs --test tests/decor-stage.test.mjs
find decor/mojia -type f \( -name '*.webp' -o -name '*.png' -o -name '*.svg' -o -name '*.avif' \) -size +512k
# ↑ If there is any output, the file size exceeds the limit. Compress the file and add it to the repository.
```

Manual browser testing: Switch to the "Mojiya" theme and verify that only the background is visible on a narrow screen (<1100px), and that the text in the function panel is readable without interference from the background.