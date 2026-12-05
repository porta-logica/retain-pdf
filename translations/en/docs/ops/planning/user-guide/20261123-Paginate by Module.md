> English translation of [docs/ops/planning/user-guide/20261123-按模块分页.md](../../../../../../docs/ops/planning/user-guide/20261123-按模块分页.md). The Chinese original is authoritative.

# User Manual: Organized by Modules

2026-11-23 In the initial phase, a user suggested, "Organize it by module, so the subsequent code won't be redundant."  This changed the original approach of dividing the manual based on user tasks.

## Decisions Made

- **One Frontend Module, One Page:** `docs/guide/<module>.md`. The filename corresponds to the directory name of the module in `frontend/web/src/features/<module>`. Each feature is described only on its dedicated page, with links to other relevant pages (as previously discussed in chapters 3 and 4 regarding real-time translation and revisions to this section).
- **Quick Start:** `docs/guide/README.md` provides a brief overview of the process (installation → entering the key → adding a PDF → checking progress → reading), with links to the relevant module pages for details.  A table below lists all the pages, categorized by feature.
- **Installation:** The installation process has its own dedicated page: `install.md`.
- **Modules Without Dedicated Pages:** `artifacts`, `jobs`, `job-detail`, and `editorial-room` are documented in `book-detail.md`. The `admin` and `auth` modules are only relevant to the discontinued multi-user version and will not be documented. These are marked as `COVERED_ELSEWHERE` in the test suite.
- **"?" in Setting Pages:**  Setting sections are registered using a `SettingsSection` object, including a required `guide` property (the module name; set to `null` for multi-user-specific sections). The system generates the URL based on this information: `https://github.com/wxyhgk/retain-pdf/blob/main/docs/guide/<module>.md`.  A separate link table is not maintained. For features that register their own sections, the `guide` property corresponds to the name of the module they belong to.
- **Screenshots:**  The screenshot script includes annotations for each image, specifying which module it belongs to.  Screenshots are stored in `docs/guide/images/<module>/`.
- **Testing:** `frontend/web/tests/architecture/user-guide-coverage.test.mjs` ensures that each module has a corresponding documentation page or a record indicating where the documentation is located. Each `guide` has a corresponding page, and the feature section's `guide` property matches the module name. Each page is associated with a specific module and is listed in the table in the README file.

## Changes Made

- **Settings Page:** The "Total Usage" section previously stated, "Only model tokens are counted, and costs are not estimated." However, the first item on the page displays an estimated cost based on pricing. This has been changed to, "The estimated cost is based on the service provider's publicly available pricing; the actual cost will be reflected in the invoice."

## To Be Done

- **Screenshots for Reading Pages:**  Screenshots for the reading pages still need to be taken from the publicly available papers in `tests/fixtures/pdfs/`, and then mirrored from the local backend.
- **Currently Only in Chinese:** The documentation is currently only available in Chinese.