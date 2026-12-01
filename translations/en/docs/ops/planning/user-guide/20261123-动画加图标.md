> English translation of [docs/ops/planning/user-guide/20261123-动画加图标.md](../../../../../../docs/ops/planning/user-guide/20261123-动画加图标.md). The Chinese original is authoritative.

# User Manual Redesign: Animation + Icons

2026-11-23 User: "There's too much text in the tutorial. I suggest using more animations and icons." We're piloting the redesign on three pages (Quick Start, Adding PDFs, Book Details). After reviewing the preview, the user said, "Merge it."

## Finalized Design

- **Page Layout:** A short, looping animated sequence at the top of the page demonstrating the operation → 3-5 lines of steps with icons → A table showing "Desired Outcome → Click Here" → Detailed information is hidden within `<details>` tags (collapsed by default).
  When a link from elsewhere points to a title within a collapsed section, the user manual popup will first expand the section and then scroll to the relevant content.
- **Animations:** The `frontend/web/scripts/guide-media.mjs` script (formerly `guide-screenshots.mjs`, the command is now `npm --prefix frontend/web run guide:media`) uses mock data to record the operations.
  We add mouse cursors and click animations. FFmpeg extracts frames (8 frames per second, 880 pixels wide), and `img2webp -mixed` combines them into a looping animated WebP image. These are saved as `guide/images/<module>/<name>.webp`.
  Using a purely lossy compression method can degrade the interface, so `-mixed` allows us to select the best frame for each animation. Animations are approximately 10 seconds long and range from 250KB to 550KB. The `GUIDE_MEDIA_FRAMES=<directory>` setting allows users to save the frames and view them individually.
- **Icons:** The same script generates SVG icons from lucide-react (the same set used in the software interface) and saves them as `guide/icons/<name>.svg`. They have a gray border and are visible in both light and dark themes. In the main text, these icons are referenced using the Markdown image syntax (e.g., referencing files in the `icons` directory like `plus.svg`) and are displayed inline with the text. They also render correctly on GitHub.

## Remaining Tasks

- Redesign the remaining 13 pages according to this format. The user wants to review the file sizes before deciding whether to include animations on every page (full animation set would be approximately 4-6MB and would be included with the installation package).
- The animations for the "Reading" pages should be created using recordings of publicly available research papers.