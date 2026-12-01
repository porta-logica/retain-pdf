> English translation of [frontend/packages/reader/src/LEGACY.md](../../../../../../frontend/packages/reader/src/LEGACY.md). The Chinese original is authoritative.

# Current Status of the Legacy Reader

The old pdf.js Reader engine has been removed from the current production pipeline. This file is retained for documentation purposes, to clarify boundaries and prevent historical comments or filenames from being misinterpreted as indicating continued support for a fallback mechanism.

## Current Facts

- `frontend/web/reader.html` only loads `dist/reader.bundle.js`.
- `frontend/web/src/app/reader/entry.tsx` registers RetainPDF adapters and then calls `@retainpdf/reader/boot`.
- `frontend/packages/reader/src/boot.tsx` always mounts the react-pdf `ReaderApp` without any engine selection branches.
- `frontend/web` no longer contains `src/pages/reader/legacy`, `src/js/reader`, or `src/styles/entries/reader-legacy.css`.
- The current CSS build only generates `home.css`, `detail.css`, and `reader.css`.
- `?engine=legacy` is no longer a supported runtime entry point; this parameter in old bookmarks will not activate a different engine.

## Instances Where "legacy" May Still Be Seen

A small number of historical naming conventions are retained in the repository, but their meaning is not equivalent to the old engine still being present:

- `legacy` in payloads, `localStorage`, or field reads: This refers to compatibility with older data structures.
- "Align with legacy" in comments: This describes the source of interactive semantics, not a runtime dependency.

The `frontend/web/dist/css/` directory now only contains the current build artifacts: `home.css`, `detail.css`, and `reader.css`. There is no `reader-legacy.css` anymore.

New features should not be integrated with these historical fragments, and the branch that allowed switching engines based on query parameters should not be restored. If a second reading engine is truly needed, it should be designed as a new feature, with a new public API, adapter contracts, CSS artifacts, and tests, rather than resurrecting the old path.

## Verification Commands

```bash
# The web host should only contain the current Reader entry point and adapters
find frontend/web/src/app/reader -type f | sort

# The current build entry point should not contain "reader-legacy"
rg -n "reader-legacy|engine=legacy" \
  frontend/web/scripts/build-css.mjs \
  frontend/web/src/styles/entries \
  frontend/web/src/app/reader

# The Reader boot should only mount the current ReaderApp
sed -n '1,200p' frontend/packages/reader/src/boot.tsx
```