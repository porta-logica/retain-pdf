> English translation of [frontend/web/src/app/home/composition/README.md](../../../../../../../../frontend/web/src/app/home/composition/README.md). The Chinese original is authoritative.

# home/composition

Homepage assembly layer. **Only wiring, no business logic.**

Comparison of features ( `js/features` vs `pages/home/features` ) can be found in **`src/FEATURES.md`**.

## Rules (Mandatory Reading for Future Maintenance)

1. **No more central gateway.**
   - `composition/external.ts` and the `external/` bucket were dissolved in batch 5B, release B8
     (Blueprint §5.2: It is not allowed to replace it with a new global barrel, as that simply moves the same problem).
   - The 9 `create-*.ts` factories directly connect to their respective sources: `@/platform/{config,contracts,store,utils,api}`,
     `@retainpdf/domain/{job,job-status}`, and the `index.js` files for each feature.
   - `architecture-boundaries.test.mjs` has an assertion that prevents this gateway from being resurrected.

2. **Factories return objects, do not write mutable `ctx`.**
   `createXxx(...)` returns its own output; `create-home-composition.ts` explicitly assigns values to `features` / `domains`.

3. **`features` is the only mutable registry.**
   Late binding (A is assembled when B has not yet been created) is read through `features.xxx` and called after the assembly is complete.

4. **All components are initialized at runtime.**
   `job-runtime` / `recent-jobs` / `artifact-downloads` are created during the composition phase and are not lazily loaded within the `initialize` function using `if (!feature)`.

5. **Event registration order is contractually defined.**
   `workflowDialog.bindEvents()` must precede `mountRecentJobsFeature`
   (When `closeTranslationWorkflow`, the DOM `data-open` attribute must be written first, so that `recent-jobs` can `scheduleRefresh`).

## Files

| File | Responsibility |
|------|------|
| `../create-home-composition.ts` | Ordered wiring entry point (formerly `composition.ts`, to avoid naming conflicts with the `composition/` directory) |
| `external.js` | External dependencies barrel |
| `create-bridge.js` | 3b callback bridge |
| `create-workflow-upload.js` | Workflow + upload |
| `create-credentials.js` | Credentials |
| `create-glossaries-app-update.js` | Glossary + update |
| `create-status-domain.js` | Status card / detail / reader |
| `create-library-domain.js` | Library / recent-jobs ports / collections |
| `create-app-actions.js` | Submit task |
| `create-runtime-features.js` | Job runtime / recent jobs / artifacts |
| `create-lifecycle.js` | Initialize / dispose |
| `build-home-services.js` | External HomeServices object |