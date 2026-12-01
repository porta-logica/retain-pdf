> English translation of [frontend/web/guide/README.md](../../../../../frontend/web/guide/README.md). The Chinese original is authoritative.

# RetainPDF User Manual

RetainPDF translates PDFs into Chinese, striving to preserve the original layout: formulas, charts, headers, footers, and columns remain in their original positions. The translated books are placed in your personal library, where you can read the original and translated versions side-by-side, or directly edit the translated text.

This manual is intended for users of the software. For first-time users, follow the "Quick Start" guide below. For information on specific features, refer to the "Feature Reference" section.

## Quick Start

![Add a PDF](../../../../../frontend/web/guide/images/ingest/add-pdf.webp)

1. [Install](install.md) the desktop version and open it.
2. The first time you open it, a configuration window will appear. [Enter your API Key](credentials.md) and click "Save and Start."
3. Click ![＋](../../../../../frontend/web/guide/icons/plus.svg), drag and drop the PDF file into the window, and click ![Translate](../../../../../frontend/web/guide/icons/translate.svg) to **translate directly**.
4. View the progress in the [book details](book-detail.md). You will be [notified](notify.md) when the process is complete.
5. Click ![Compare Reading](../../../../../frontend/web/guide/icons/read-compare.svg) to **read side-by-side**, displaying the original and translated text next to each other [in the reader](reader.md).

The buttons at the bottom are: ![＋](../../../../../frontend/web/guide/icons/plus.svg) Add PDF · ![Task Center](../../../../../frontend/web/guide/icons/task-center.svg) Task Center · ![User Manual](../../../../../frontend/web/guide/icons/help.svg) User Manual · ![Settings](../../../../../frontend/web/guide/icons/settings.svg) Settings.

## Feature Reference

Each page corresponds to a specific feature within the software. The "?" next to each title in the Settings section will directly open the corresponding page in this manual.

| Feature | Location |
| --- | --- |
| [Installation and First Launch](install.md) |  |
| [Library](library.md) | Opens the software's homepage: bookshelf, filters, sorting, search |
| [Collections](collections.md) | Top "Collections" menu |
| [Add PDF](ingest.md) | Bottom "+" button |
| [Task Center](task-center.md) | Bottom pulse icon |
| [Book Details](book-detail.md) | Click on a book in the bookshelf: progress, files, quality, terminology, error handling, re-translation |
| [Reading and Editing Translations](reader.md) | "Compare Reading" within the book details |
| [API Key Settings](credentials.md) | Settings → API Key Settings |
| [Glossaries](glossaries.md) | Settings → Glossaries |
| [Usage and Costs](usage.md) | Settings → Total Usage |
| [Synchronization](sync.md) | Settings → Synchronization |
| [Backup](backup.md) | Settings → Backup |
| [Notifications](notify.md) | Settings → Notifications |
| [LAN Sharing](lan-share.md) | Settings → LAN Sharing (Desktop Version) |
| [Appearance and Command Line](settings.md) | Settings → Appearance; Command-line tools are in Settings → Update (Desktop Version) |
| [Update](app-update.md) | Settings → Update (Desktop Version) |

<!--
For the manual writers (this is a comment and will not be displayed in the software or on GitHub):
- One frontend module (frontend/web/src/features/<module>) per page, with the filename being the module name.  Write about a specific feature only on its module's page, and link to other pages.
- The "User Manual" section at the bottom of the software opens these files: The table above is the left-hand directory, and links and images are written with relative paths.
- In the settings registration, the "guide" field should contain the module name. The "?" next to the title opens the corresponding page in the manual.
- frontend/web/tests/architecture/user-guide-coverage.test.mjs checks that each module has a manual page, that each guide has a corresponding page, and that each page is listed in the table above.
- Screenshots and operation animations (images/<module>/*.jpg, *.webp) are automatically generated using demo data and do not contain real books or API keys.  The small icons (icons/*.svg) are generated from the same icon set used in the software.  After making changes to the interface, run npm --prefix frontend/web run build, then npm --prefix frontend/web run guide:media.
- Each page starts with operation animations and a few lines of steps with icons, followed by a table like "Want to → Click here". Details are hidden within <details> (collapsed by default).
-->