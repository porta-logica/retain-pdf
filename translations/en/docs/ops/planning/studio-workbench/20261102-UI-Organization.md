> English translation of [docs/ops/planning/studio-workbench/20261102-界面整理.md](../../../../../../docs/ops/planning/studio-workbench/20261102-界面整理.md). The Chinese original is authoritative.

# Studio Interface Optimization: No Clutter, No Redundancy, Consistent Naming

2026-11-02. Continuing from [Rooted in Notes](20261102-Notes-as-the-Foundation.md).

## The Problem

A user commented: "The current frontend feels very strange." After walking through a workflow (one note, opening a "book," adding two more, navigating to the library), the user identified four issues, agreeing with three of them. They also added:
"The RetainPDF reading page needs a major overhaul; it's currently very difficult to use."

- **Too crowded:** When opening a "book," the screen is divided into four panels (page tree, book, notes, and the file panel on the right), leaving less than half the screen width for the book itself.
- **Overlapping interfaces:** The "book" tab contains the entire RetainPDF reading page with its own "close" button. The library also includes RetainPDF's own "AI Q&A," along with Studio's AI and the reading page's AI, creating three AI entry points.
- **Inconsistent naming:** In the left-hand panel, "Translation" refers to the book, while in the "Library," it refers to files.

## What Has Been Done

- When opening a "book," the right-hand panel is collapsed (similar to how it appears when a book is open in the library). Collapsing the "book" panel restores it. The book and notes each occupy one side.
- The left-hand panel's "Translation" has been renamed to "Library" (the icon has been changed to a book). The descriptions, settings, and documentation for the AI have been updated accordingly. "Library" remains unchanged because the right-hand panel already has "Files," and "Library" and "Files" are already distinguishable. Renaming would affect many prompts and the AI's tool descriptions.
- Within the Studio environment:
  - RetainPDF's library no longer displays its own "AI Q&A" at the top (`:root[data-embed="studio"]`).
  - The book tag next to the notes includes `embed_pane=beside` when Studio loads the reading page, preventing the "close" button from appearing (the tag itself can close it); the reading page in the library still displays the "close" button.
  - The floating "AI" on the reading page is retained: when a "book" is opened and the right-hand panel is collapsed, this becomes the entry point for Studio's AI (which opens Studio's AI).

## What Remains to Be Done

- **Major overhaul of the reading page:** Thoroughly test the reading page with a single book across the entire width of the screen, identify usability issues, create a visual mockup based on user feedback, and then proceed with the changes. This will be done in conjunction with "refactoring the reader into a component."
- Improve the "+" menu for adding books (the user did not select this option during the current session).