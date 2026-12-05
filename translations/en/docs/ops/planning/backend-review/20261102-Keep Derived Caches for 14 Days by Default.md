> English translation of [docs/ops/planning/backend-review/20261102-派生缓存默认保留14天.md](../../../../../../docs/ops/planning/backend-review/20261102-派生缓存默认保留14天.md). The Chinese original is authoritative.

# Derived Cache Default Retention Period: 14 Days

2026-11-02 User Defined. This change modifies the section "Default value of 0 does not clear" in the document "[2026-10-24 Periodic Cleanup of Derived Cache](20261024-Periodic%20Cleanup%20of%20Derived%20Caches.md)".

## Reason for the Change

- Initially, the default setting was to disable the feature: only derived caches that could be rebuilt were deleted, and the decision of whether or not to delete them was left to the deployment team.
- During disk cleanup (data/jobs: 1.6GB, approximately 50 tasks), the following were identified: "render_prepare" (artifacts/render_prepare/), "prewarm" (artifacts/render_prewarm/), and "linearized PDF" totaling approximately 270MB. All of these could be rebuilt, so keeping the feature disabled resulted in only an increase in storage usage.

## What Changed

- `RUST_API_DERIVED_CACHE_RETENTION_DAYS` is now set to the default value of `14` (matching the `DEFAULT_DERIVED_CACHE_RETENTION_DAYS` in `retainpdf-core`). Setting it to `0` still disables the feature.
- The criteria for what is deleted and what is not remain the same:
    - Derived caches for completed tasks and books, including Word documents, comparison PDFs, linearized PDFs, page previews, "render_prepare," and "prewarm" caches, are deleted if they are older than 14 days.
    - The following are not deleted: translated PDFs, source text, translation results, cover thumbnails, and "prewarm" lists. Directories referenced by queued or currently running tasks are not touched.
- When a deleted derived cache is needed again (e.g., during a re-download, page turn, or local re-rendering), it will be regenerated (generating the entire book's Word document takes several minutes, while "render_prepare" takes approximately a few seconds).