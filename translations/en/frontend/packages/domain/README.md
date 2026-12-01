> English translation of [frontend/packages/domain/README.md](../../../../../frontend/packages/domain/README.md). The Chinese original is authoritative.

# @retainpdf/domain

Framework-agnostic RetainPDF logic for jobs, job status, AI, and sessions. (The assembly of the payload for submitting items to the "bookshelf" is not included in this package; it belongs to `frontend/web/src/features/library/domain/documents/`.) This package has no React or transport dependencies and publishes standard ESM JavaScript along with TypeScript declarations from the `dist` directory.

## Public entry points

Only the explicitly listed package entry points are public:

```ts
import { buildElapsedViewModel } from '@retainpdf/domain'
import { normalizeJobPayload } from '@retainpdf/domain/job'
import { buildJobStatusViewModel } from '@retainpdf/domain/job-status'
import { describeToolEvent } from '@retainpdf/domain/ai'
```

Source paths and individual implementation files are intentionally not exported. Instead of importing `src` or relying on wildcard subpaths, add a deliberate "barrel" entry when a new public interface is needed.

## Consumer setup

Declare `@retainpdf/domain` as a workspace dependency and allow the package manager to resolve it. Consumers should not alias `@retainpdf/domain` to `frontend/packages/domain/src` in their Vite or TypeScript configuration. Build this package before any consumer builds so that its `dist` artifacts are available.

## Development

```bash
npm run typecheck --prefix frontend/packages/domain
npm run build --prefix frontend/packages/domain
npm run test:types --prefix frontend/packages/domain
npm run test:imports --prefix frontend/packages/domain
npm run test:pack --prefix frontend/packages/domain
```

`npm test --prefix frontend/packages/domain` runs the complete test sequence. The `build` command first removes the previous `dist` directory to ensure that renamed or deleted modules do not persist as stale package artifacts. The `prepack` command rebuilds the package, and the pack verification confirms that every exported type and JavaScript target is present while the `src` directory remains unpublished.