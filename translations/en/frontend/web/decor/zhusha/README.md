> English translation of [frontend/web/decor/zhusha/README.md](../../../../../../frontend/web/decor/zhusha/README.md). The Chinese original is authoritative.

# "Zhu Sha" Hand-Painted Decorative Package - Material Specifications

This theme design is based on the user's provided mockup: a light yellow paper background, thick dark-colored outlines, solid shadow offset to the lower right, red accents, a book card with a folded corner and a "currently reading" bookmark ribbon, a character in the lower right corner, and red cloud patterns in the four corners.

**Task Assignments:**

| Part | Responsible | Location |
|---|---|---|
| Colors, outlines, shadows, button shapes, and book card shapes | Code (theme variables) | `frontend/packages/ui/styles/themes/zhusha.css` |
| Bookmark ribbon, book card fold | Code (pure CSS, no images) | Same as above |
| Title font (Wamai Wenkai Medium, OFL) | Code + subsetted font file | `fonts/wenkai-medium.woff2` (GB2312 Level 1 common characters + symbols, approximately 960KB), `fonts/OFL-LXGW-WenKai.txt` |
| Background (paper texture + cloud patterns in the four corners), character | **Assets, placed in this folder** | `frontend/web/decor/zhusha/` |

The theme will be functional even before all assets are ready; it will just lack the background image and character.

For more information:
* Theme Customization: [Complete Theme Customization](../../../../docs/ops/planning/theme-customization/20261124-Fully-Customizable-Themes.md)
* Decor Pack Implementation: [Decor Pack Contract](../../../../docs/core/frontend/theme-system/DECOR_PACKS.md)
* Example: [Mo Jia](../mojia/ASSETS.md)

---

## 1. Required Images

### 1.1 `bg.webp` - Full-Screen Background (Required)

*   **Content:** Light yellow paper background with a slight paper texture. The red cloud patterns should only be placed in the **four corners** (as shown in the design mockup, including the upper left, upper right, and lower left).
*   **Dimensions:** 1920x1080 (16:9). The image will be cropped to fit the screen. Leave a 5% margin on all four sides to avoid crucial patterns being cut off.
*   **Center Area:** Approximately 70% x 70% of the center area is reserved for the bookshelf panel and will be covered. Do not place any elements in this area.
*   **Cloud Pattern Size:** The background should be scaled to fit the entire screen. On a 1280x800 window, the entire image will be scaled down to approximately 0.74x and then cropped on the sides. The cloud patterns should be constrained horizontally to within **15%** of the left and right edges (≤ 290px from the edge on a 1920px wide image) and vertically to within **18%** of the top and bottom edges to avoid overlapping the "Entire Library" title and view switching controls on a 1280px wide display.
*   **Edges:** Avoid creating stretched patterns on the edges, as the edges will be visible when the image is scaled to fit.
*   On 2026-11-24, the initial version of the cloud pattern was too large and had stretched patterns on the edges. The following steps were taken to correct this: the paper texture was mirrored and filled to create a seamless pattern, the four cloud patterns were extracted, scaled down to 70%, positioned 40px from the edges (upper left: 40–283 × 30–140, upper right: 1624–1880 × 30–154, lower left and right: similar), and then re-integrated into the background. Future image replacements should maintain this size.
*   **Brightness:** The overall background should be light, as the bookshelf panel is a semi-transparent paper overlay. If the background is too dark, it will show through and affect the readability of the text.  A suggested base color is `#f3e9d6`, with the cloud patterns in Zhu red (`#c8372d`), potentially with a dark outline.
*   Transparency is not required.

> The cloud patterns should be integrated directly into the background image, not created as four separate images.  A character will be placed in the lower right corner, so separate corner images would conflict with the placement of the character. Also, on narrow screens (width less than 1100px), only the background is displayed, and separate corner images would be hidden.

### 1.2 `character.webp` - Character in Lower Right Corner (Required)

*   **Content:** A hand-drawn-style character (a person holding a book) as shown in the design mockup, placed on top of the lower right edge of the bookshelf panel.
*   **Dimensions:** 600x840, with a **transparent background**. The character should occupy approximately 95% of the canvas height and be positioned in the **lower right corner** (the bottom or lower edge of the character's feet/body should be aligned with the bottom edge of the canvas, and the right side of the character should be aligned with the right edge of the canvas), facing towards the center of the screen.
*   **Style:** Thick dark outlines + flat colors, consistent with the thick outlines and shadows used in the interface. The color palette should primarily consist of Zhu red, light yellow, and dark colors.
*   (Optional) Clicking on the character can trigger a slideshow of a few sentences. If desired, please write the text in the "4. Delivery List" section below, and I will add it to the configuration.

### 1.3 Optional

*   `prop-left-top.webp`: A small object floating in the upper left corner (e.g., a kite, paper crane, or ribbon). 560x720, transparent, occupying only the upper half of the canvas.  Only objects that appear to be flying should be placed in this area; stationary objects will look like stickers.
*   Replacement images for the bottom bar buttons (e.g., replacing the "+" with a gear, as in the Mo Jia theme): This will be addressed later, after the theme design is finalized.

---

## 2. Technical Requirements (Must be Met to Pass Testing)

*   **Format:** `webp` (preferred), `png`, `avif`, `svg`; Characters and props **must have a transparent background**.
*   **File Size:** Individual files **≤ 512 KB**. Webp compression reference: `magick input.png -quality 85 -define webp:alpha-quality=95 output.webp`.
*   **Color Space:** sRGB.
*   **File Names:** Use the file names specified above. If replacing existing assets, simply overwrite the existing files with the new files.
*   Only use images that you have created yourself or that have been licensed for commercial use (the project is MIT open source, and the assets will be included in the installation package).
*   Include the source/license information in the delivery list below.

---

## 3. After Uploading

Once you have uploaded the images to this folder, please let me know. I will:

1.  Create `manifest.json`: Set the background to `backdrop` and the character to `right-bottom-fg` (placed on top of the panel so the hem of the robe does not get covered).
2.  Create the theme file `zhusha.css` and add "Zhu Sha Hand-Painted" to the "Appearance" settings.
3.  Take screenshots, compare them to the design mockup, adjust the position and colors, and run the decor pack tests:

```bash
cd frontend/web
node --import ./tests/helpers/register-jsx.mjs --test tests/shared/decor-stage.test.mjs tests/contracts/decor-contract.test.mjs
find decor/zhusha -type f \( -name '*.webp' -o -name '*.png' -o -name '*.svg' -o -name '*.avif' \) -size +512k
# ↑  If there is any output, the file size exceeds 512 KB; it needs to be compressed further.
```

---

## 4. Delivery List (Fill out after completion)

| File | Dimensions | Size | Source / License | Notes |
|---|---|---|---|---|
| `bg.webp` | 1920x1080 | 35 KB | User-created, no copyright issues (2026-11-24) | Cloud patterns in the corners; cloud patterns resized and edges redone, see 1.1 |
| `character.webp` | 600x840, transparent | 70 KB | User-created, no copyright issues (2026-11-24) | Girl holding a book, facing the upper left; no click-to-show text |
| `prop-left-top.webp` (Optional) |  |  |  |  |