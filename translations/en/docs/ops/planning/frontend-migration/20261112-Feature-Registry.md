> English translation of [docs/ops/planning/frontend-migration/20261112-功能登记表.md](../../../../../../docs/ops/planning/frontend-migration/20261112-功能登记表.md). The Chinese original is authoritative.

# Feature Registry: Adding a new feature involves adding a row to the feature registry.

2026-11-12

## Why

User: "There will be many features in the future, and I'm worried that it will be difficult to manage them."

Looking at how new features have been added recently, each one has modified the same set of common files:

| Feature | Modified files outside of its own directory |
|---|---|
| Notifications (10-25) | `HomeApp.tsx`, `SettingsDialog.tsx` + settings icon, `SettingsDialogSlot.tsx`, `home.css`, desktop interface, `FEATURES.md` |
| Sync, Backup (10-09) | `HomeApp.tsx`, `SettingsDialog.tsx`, `home.css`, interface entry point + mock data, desktop interface |
| Usage (10-09) | Same as above, plus book details popup and its "Overview" tab |
| Login (10-10) | Three page entries, reader connector, submission check, `SettingsDialog.tsx`, `home.css`... |

The most modified common files in October: `home.css` 31 times, book details "Progress" tab 26 times, book details popup 22 times, `HomeApp.tsx` 17 times, `SettingsDialog.tsx` 11 times. The settings columns and the list of book details tabs are all written in one file, and `HomeApp.tsx` and `SettingsDialog.tsx` are already 339 lines long (module line limit is 380).

## What is being defined

Instead of a full-fledged plugin system (runtime registration, enabling/disabling, lifecycle, separate packaging), which has benefits like "allowing external developers to add features, features can be released or charged separately, users can enable/disable features themselves, and multiple versions can be created," which are not currently implemented, and which introduces drawbacks like errors shifting from compile time to runtime, making debugging more difficult, and making it harder to change interfaces, and requiring us to first separate the shared state (24 fields in the homepage service container). The desktop main process uses Cordis plugins because the components there have real lifecycles, which web front-end features do not.

Instead, we will use a **registry**: For things that are frequently added, each feature will have a registry entry in its own directory (name, icon, order, what to display), and the homepage will render it based on the table. Adding a feature = adding a row to its own directory + a row in the table. That row is intentionally left there – it's easier to find and delete than automatically scanning the directory, and type checking and packaging remain the same. The content of the registry is exactly what will be exported by the plugin in the future. When the time comes to pluginize, just replace "import from the table" with "runtime registration".

This will be done in three steps:

1. **Settings Columns**: (This part, pilot). Most of the recently added features have a settings column. This will have the smallest modification.
2. **Book Details Tabs** and **Homepage Popup**: Implement this using the same approach.
3. **Feature Dependency Checks**: (New features should only depend on the common layer by default. If a feature depends on another feature, a reason must be registered, and mutual references are not allowed. The book library ↔ collection currently have mutual references, so they will be registered as is, only allowing removal and not addition). Also, update the "New Feature Checklist" in `FEATURES.md` (and correct the outdated "15 features", which is now 20 directories).

## How to implement Settings Columns

- The `SettingsSection` type is placed in `ui/settings/` (a neutral location that can be referenced by both the feature and assembly layers): `id` (also the value of `data-settings-tab` and `data-settings-panel`), `label`, `Icon`, `order`, title and description, `render({ active, setupMode })`, `lazy` (only render content when selected, default is true; settings like "credentials" and "appearance" should be `lazy: false`), `onShow` (pre-load when selected, used to pre-fill the form for interface settings), `subtitle`.
- `SettingsDialog` becomes a generic shell: It receives a list of `sections`, sorts them by `order`, and renders the navigation and each column; it no longer knows which columns are available. The original `TABS`, `PANE_HEADS`, and nine `*PanelSlot` parameters are removed. If a column is required when opening, but not in the table, it will fall back to the first column.
- The settings columns for the homepage service will not be registered by each feature and exported, but instead will be assembled in the assembly layer `app/home/shell/settings-sections.tsx` using a service. User permissions are also defined here (originally `hiddenTabs`).
- The test conventions remain the same: `#app-settings-dialog`, `data-settings-tab` / `data-settings-panel`, `hidden` toggle, `#glossary-btn`, `#theme-appearance-panel`, `#app-update-btn`, etc.
- Add a test: The `id` values in the table must be unique, and the `order` values must be unique. The settings shell should not display the names of specific columns (to prevent them from being written back).

## How to implement Book Details Tabs (Second step, to be completed on the same day)

The difference from settings columns is that the six tabs of the book details are all part of the book details itself. The "Overview", "Progress", "Files", and "History" tabs use the internal state of the details popup (document, task list, product center, coverage), which cannot be easily separated. Therefore:

- The `BookDetailTab` format is placed in `ui/book-detail/`: `id`, `label`, `title`, `Icon`, `order`, `lazy`, `available` (whether this tab is available for this book), `render(context)`; `context` only contains things that are commonly used by all tabs – the book's `documentId`, `jobId`, book title, whether the popup is open, the current tab, `selectTab`, `openPinnedJob`, `openSettings`.
- The tabs shell `BookDetailRightTabs` only renders based on the table (sorting, lazy loading, one layer per tab for error handling), and removes `BOOK_DETAIL_TABS` and one parameter per tab.
- "Overview", "Progress", "Files", and "History" are assembled into a table item within the `BookDetailDialog`; "Quality" and "Glossary" are independent items ( `tabs/standalone-tabs.tsx`), which is how other features add tabs.
- Tabs from other features: The assembly layer `app/home/shell/book-detail-tabs.ts` has `EXTRA_BOOK_DETAIL_TABS` (currently empty), which is passed to the book details on the homepage, and rendered together with the feature's own tabs based on `order` (Overview 10, Progress 20, Files 30, Quality 40, Glossary 50, History 60).
- Registry: `book-detail-tabs-registry`: The tabs shell does not write the names of specific tabs, and all tab `id` values and `order` values must be unique.

## How to implement the third step (to be completed on the same day)

- **Homepage Popup**: The glossary, task details, reader jump, soft open reader, collection, book details, download prompt host, and run reminder, along with their `*Slot`s, are moved from `HomeApp.tsx` to `app/home/shell/home-overlays.tsx`'s `HOME_OVERLAYS` table, keeping the order the same (which is the mount order). `HomeApp.tsx` changes from 339 to 265 lines.
- **Feature Dependency Checks**: `tests/architecture/feature-dependencies.test.mjs`: There are 9 features with cross-feature dependencies, which are registered as `ALLOWED` (each entry specifies what it actually references). New dependencies must be registered, and those that are no longer needed must be removed. Mutual references are not allowed (the current book library ↔ collection are registered in `KNOWN_CYCLES`, and only removal is allowed).
- **`FEATURES.md`**: The number of features changes from 15 to 20, and the feature table is updated with auth, backup, sync, and usage. The book details section is changed to six tabs; the "unique exception: 15 feature files are subject to the app's service container" section is updated to reflect the current state (no feature references the app); add a "add a new feature" checklist; add three entries to the registry table.