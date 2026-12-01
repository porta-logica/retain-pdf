> English translation of [frontend/web/src/app/detail/README.md](../../../../../../../frontend/web/src/app/detail/README.md). The Chinese original is authoritative.

# `app/detail` – Task Details Page

`detail.html` serves as the entry point and page shell.

```text
app/detail/
├── entry.tsx      # Mount point: `mountShellPage("detail-root", <DetailApp/>)`
└── DetailApp.tsx  # Page shell: orchestrates job fetching, markdown rendering, and download toasts.
```

## Boundaries

The page **does not contain any UI components or imperative logic**. These belong to the `job-detail` feature:

| Content | Location |
|---|---|
| Five UI components (Header / JobSummary / ErrorDiagnostics / Artifacts / Events) | `features/job-detail/ui/page/` |
| Imperative logic for overview / markdown / resume / artifacts | `features/job-detail/domain/page/` |
| Status details modal (shared across the homepage) | `features/job-detail/{ui,domain}/` |

All cross-feature references in `DetailApp.tsx` must go through `@/features/job-detail/index.js`.

## History

There was previously a `external.ts` file, which served as the sole entry point for this page to access `src/js/*`.
`src/js/` was completely removed in batch 5B, and this gateway was subsequently dissolved in C1. The 13 symbols it exposed have now been moved to the new location (`features/job-detail/index.js`, `@retainpdf/domain/*`, `@/platform/utils/*`), and can be accessed directly without the need for an intermediary layer.

`architecture-boundaries.test.mjs` contains an assertion that prevents this gateway from being resurrected.