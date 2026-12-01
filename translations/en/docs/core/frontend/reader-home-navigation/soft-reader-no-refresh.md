> English translation of [docs/core/frontend/reader-home-navigation/soft-reader-no-refresh.md](../../../../../../docs/core/frontend/reader-home-navigation/soft-reader-no-refresh.md). The Chinese original is authoritative.

# Homepage ↔ Reader: Close Without Refresh (Soft Reader)

**Date:** 2026-07-21
**Scope:** `frontend` - Opening a PDF reader from the homepage, returning to the bookshelf upon closing.
**Status:** Implemented

---

## 1. Problem

1. When entering the reader from the homepage, there is no "Close / Return to Homepage" button in the top right corner.
2. Upon closing (clicking "×"), the entire homepage refreshes, causing the bookshelf scroll position to be lost.
3. The user expects the bookshelf to immediately reappear when the reader is closed, as if the website wasn't reloaded.

---

## 2. Evolution of Solutions

| Stage | Solution | Problem |
|------|------|------|
| A | Homepage: Radix Dialog + **iframe** embedding `reader.html` | Lifecycle issues with two documents, postMessage complexity, styling conflicts, easily becomes a "popup". |
| B | Homepage: `location.assign(reader.html)` for a full page redirect | Closing only allows `history.back() / assign(index.html)`, the homepage is unloaded, resulting in a **noticeable reload**. |
| C (Current) | **Soft Reader**: Homepage remains active + full-screen reader overlay | Closing "×" does not refresh, scroll position is naturally preserved; the address bar still shows `reader.html?…`. |

Users explicitly dislike the "iframe wrapped in a dialog" approach, but are willing to accept a full-screen overlay (used to avoid refreshing the homepage) - technically, it's still an iframe loading the entire reader SPA, but **without** a dialog popup.

---

## 3. Root Cause

### 3.1 Why the "Refresh"?

```
Homepage index.html  ──location.assign──►  reader.html
       ▲                                    │
       └──────── assign(index) / back ──────┘
```

- When `assign` is used to leave the homepage, the **homepage document is destroyed** (React tree, scroll container, polling state are all lost).
- Even when using `history.back()` to close:
  - With **bfcache** enabled, it might appear to restore instantly (however, polling and similar operations in this project can make **bfcache unstable**).
  - Without bfcache, the browser **reloads** `index.html` → the user perceives this as a refresh.
- The bookshelf scroll position is located in `#recent-jobs-scroll-body` (not `window`), and a hard reload will **not** automatically restore the `scrollTop` of this element.

### 3.2 Why sessionStorage Scroll Recovery Isn't Enough

A solution was previously attempted to "save scroll position before leaving and restore it upon return":

- This mitigates the position loss when **returning to the homepage**, but
- It **cannot eliminate** the feeling of a full-page white screen or a React cold start refresh.

To avoid a refresh, the **homepage document must remain active**.

---

## 4. Solution: Soft Reader

### 4.1 Concept

When opening the reader from the **homepage document**:

1. **Do not** use `location.assign` to unload the homepage.
2. Use `history.pushState` to change the address to `reader.html?job_id=…` (allowing sharing and refreshing the page while still navigating to the actual reader).
3. Add a **full-screen overlay** (`SoftReaderHost`) on top of the homepage, embedding an `iframe` with `src=reader.html?…` to run the complete reader application.
4. The homepage DOM (including `#recent-jobs-scroll-body`) **remains active**.

Upon closing:

1. The reader (inside the iframe) sends a `postMessage` to the parent page.
2. The parent page uses `history.back()` to remove the soft overlay.
3. The homepage immediately reappears **without navigation reload**.

```
┌──────────── index.html（始终存活）────────────┐
│  书架 / 合集 / 收藏 …  scroll 保留             │
│  ┌──────── SoftReaderHost (fixed 全屏) ─────┐ │
│  │  iframe → reader.html + reader.bundle    │ │
│  │  [× 关闭] → postMessage → history.back   │ │
│  └──────────────────────────────────────────┘ │
└───────────────────────────────────────────────┘
```

### 4.2 Key Files

| Path | Responsibility |
|------|------|
| `frontend/packages/reader/src/shared/navigation/soft-reader.ts` | Single source of truth: `trySoftOpenReader` / `closeSoftReaderOnHost` / `handoffSoftReaderJob`, history state, message types |
| `frontend/web/src/platform/navigation/soft-reader.ts` | Web host re-export (import from package, export name unchanged) |
| `frontend/web/src/platform/navigation/home-return-state.ts` | Save scroll/tab snapshots before leaving (fallback for hard redirects) |
| `frontend/web/src/features/reader/domain/navigate-to-reader.ts` | Default soft open; `replace` still performs a hard redirect |
| `frontend/web/src/features/reader/ui/SoftReaderHost.tsx` | Full-screen overlay + iframe + popstate / message |
| `frontend/web/src/features/reader/ui/ReaderNavigation.tsx` | Listens for `openReaderRequested` → `navigateToReader`; retry stage `handoffSoftReaderJob` |
| `frontend/packages/reader/src/components/react-pdf/ReaderCloseHome.tsx` | "×": iframe sends a `postMessage`; independent page uses back/assign |
| `frontend/web/src/features/library/ui/page/useHomeReturnRestore.ts` | Restores scroll on hard redirects (fallback) |
| `frontend/web/src/styles/pages/home/library-shell.css` | `.soft-reader-host` / `.soft-reader-frame` |

### 4.3 Opening Flow (Clicking a Card on the Homepage)

```
openReaderRequested
  → ReaderNavigation
  → navigateToReader(url)
  → captureHomeReturnState({ allowBack: true })
  → trySoftOpenReader(url)          // On the homepage document
       history.pushState({ retainpdfSoftReader, readerUrl }, "", absoluteUrl)
       dispatch retainpdf:soft-reader-open
  → SoftReaderHost displays iframe
```

`location.assign` is only used when **not on the homepage document** (already on `reader.html` / `detail.html`) or when the soft open fails.

Deep links like `?view=reader&job_id=` still use a **hard redirect** with `replace: true` to `reader.html` (to avoid history loops).

### 4.4 Closing Flow

**A. Soft Open (Inside the iframe)**

```
Click "×"
  → navigateReaderToHome()
  → parent.postMessage({ type: "retainpdf:soft-reader-close" }, origin)
  → Parent page calls closeSoftReaderOnHost()
  → history.back()
  → SoftReaderHost popstate → unmounts iframe
  → Homepage immediately reappears, scroll position is preserved
```

**B. Independent `reader.html` (After bookmark/refresh)**

```
"×" → history.back() (if coming from the homepage)
  or location.assign(index.html)
  + useHomeReturnRestore attempts to restore scroll
```

### 4.5 Difference from the "Old Dialog + iframe" Approach

| | Old Dialog + iframe | Soft Reader |
|--|------------------|-------------|
| Shell | Radix Dialog, easily becomes a popup | `position:fixed; inset:0` - a true full-screen overlay |
| Homepage | Remains active, but the shell/styling are coupled | Explicitly designed with the goal of "keeping the homepage active" |
| Communication | A lot of postMessage for progress updates, etc. | Only one `close` message |
| URL | Often the homepage URL | Uses `pushState` to become the reader URL |
| Refreshing the Reader URL | Might still be on the homepage | Directly opens the actual `reader.html` |

---

## 5. Scenario Matrix

| Scenario | Behavior |
|------|------|
| Clicking a card/comparing reading → Read → Close "×" | Soft open, **no refresh**, scroll position is preserved |
| Browser "Back" button | Behaves like a soft close |
| Directly opening/refreshing `reader.html` in the address bar | Opens as a standalone reader page; closing "×" might trigger a full page load (acceptable) |
| `?view=reader&job_id=` on the homepage | Hard redirects to the reader page |
| Opening links within the reader in a new tab | Remains within the reader's own navigation |

---

## 6. Build and Verification

```bash
cd frontend/web
npm run build:css
npm run build:js
# Hard refresh the browser and test: homepage → reader → close
```

Recommended manual testing:

1. Scroll the bookshelf down a bit on the homepage.
2. Open a book.
3. Click the "Close" button.
4. Expected result: The bookshelf appears instantly, **without a white screen reload**, and the scroll position is preserved.

Related tests (navigation contracts, using mocks for navigation):

- `frontend/web/tests/reader/reader-navigation-component.test.mjs`
- `frontend/web/tests/reader/reader-close-home.test.mjs`
- `frontend/web/tests/home/home-app-component.test.mjs`

---

## 7. Future Considerations

- Add a loading overlay for the soft layer (to avoid a blank screen before the iframe loads).
- Improve scroll recovery / bfcache friendliness when closing the standalone reader page (stop polling at `pagehide`).
- If the product allows "embedding `ReaderAppReactPdf` within the same package":  the iframe could be removed, further reducing bundle size; however, the home package size would increase.

---

## 8. In a Nutshell

**The essence of closing the reader without a refresh: don't unload the homepage using a full-page navigation; instead, keep the homepage active and use a full-screen overlay with history and a full-screen layer to preserve the homepage, while the reader still runs as a complete `reader.html` application.**