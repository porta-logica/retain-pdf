> English translation of [frontend/web/src/app/reader/README.md](../../../../../../../frontend/web/src/app/reader/README.md). The Chinese original is authoritative.

# Reader host boundary

The `frontend/web` directory no longer owns the Reader UI, hooks, PDF helpers, or annotations.
Their implementation resides in `@retainpdf/reader`; this directory only contains the
RetainPDF host integration required by the MPA (Multi-Page Application).

## Startup order

`entry.tsx` deliberately performs these steps in order:

1.  Imports `./adapters/retainpdf.js`, which registers the app-specific ports via
    `@retainpdf/reader/adapters`;
2.  Calls `bootReader()` from `@retainpdf/reader/boot`.

Importing `@retainpdf/reader` itself has no side effects. It exposes components
for React hosts, while browser mounting remains an explicit host decision.

## Files kept here

- `external.ts` adapts existing `frontend/web` APIs and shared Reader ports.
- `adapters/retainpdf.ts` assembles and registers that adapter object.
- `entry.tsx` is the MPA entry point and explicitly boots the package.

Do not add package implementation proxies back under this directory. Production
code must use the public package specifiers `@retainpdf/reader`,
`@retainpdf/reader/adapters`, `@retainpdf/reader/boot`, and
`@retainpdf/reader/styles.css`. (The AI-answer exports `@retainpdf/reader/ai` and
`@retainpdf/reader/ai.css` were removed on 2026-11-03 with RetainPDF's own AI.)
Host adapter shims may consume the domain-scoped `@retainpdf/reader/runtime/*`
exports; they must never resolve files below `frontend/packages/reader/src` directly.
The one exception is shared soft-navigation: `src/platform/navigation/soft-reader.ts`
re-exports the package source so the host and ReaderCloseHome share one implementation
until the package publishes a navigation export.
The web host owns exactly four adapter entries under `features/reader/domain/host`:
`config.ts`, `content.ts`, `data.ts`, and `state.ts` (`ai.ts` was removed on 2026-11-03 with RetainPDF's own AI).