> English translation of [docs/ops/planning/user-guide/20261123-使用说明书.md](../../../../../../docs/ops/planning/user-guide/20261123-使用说明书.md). The Chinese original is authoritative.

# User Manual

2026-11-23 A user suggested creating a user manual for the frontend, and the following approach was agreed upon.

## Agreed Upon Plan

- **Target Audience:** Users of the software, primarily desktop users. A separate section will be created for the Docker web version. The manual will not explain the underlying principles or interfaces.
- **Location:** The Markdown files will be placed in the `docs/guide/` directory, alongside the code, allowing for simultaneous updates. This will also allow for direct viewing on GitHub. A website will be created later to generate content from these files.
- **Chapters:** The chapters will be organized based on the tasks users need to perform, rather than by functional modules: Installation, Key Entry, Translating the First Book, Reading, Library Management, Glossary, Usage and Fees, Synchronization and Backup, Local Network Sharing, Frequently Asked Questions.
- **Screenshots:** The `frontend/web/scripts/guide-screenshots.mjs` script will be used to generate screenshots of the pages using mock data (`npm --prefix frontend/web run guide:screenshots`). The mock data display will be hidden, the clock will be frozen, and the images will be saved as JPEGs at 2x resolution (100-200KB per image). Real books and keys cannot be displayed in the screenshots, and the interface may need to be re-rendered if changes are made.
- **Language:** The manual will initially be written in Chinese. The three README files will link to this Chinese user manual.

## Implementation Steps

1. Chapters 1-4 (Installation, Key Entry, Translating the First Book, Reading) and the first batch of screenshots; Also, update two outdated sections in the README:
    * "Reading Notes and AI" (no longer supported by us starting with Studio 11-06, RetainPDF's AI was removed on 11-03).
    * macOS "Damaged" error: users need to run `xattr` (the installation package is now signed and notarized). The old screenshot `ai-assistant.png` is no longer referenced and should be deleted.
2. The remaining chapters; Add a "?" next to each item in the settings page that links to the corresponding section in the user manual; Add a test: Ensure that each section in the settings page has a corresponding section in the user manual.

## Outstanding Issues

- Screenshots for the reading page: The mock PDF only displays a single placeholder line, making it difficult to assess the actual appearance. Use publicly available papers from the `tests/fixtures/pdfs/` directory and render them from the local backend to generate screenshots. This will be addressed in step 2.