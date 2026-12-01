> English translation of [frontend/web/src/features/book-detail/ui/ARCHITECTURE.md](../../../../../../../../frontend/web/src/features/book-detail/ui/ARCHITECTURE.md). The Chinese original is authoritative.

# Book Detail Component Boundaries

This component is responsible for displaying the details of a document associated with a specific `document_id`. It is *not* a details page for a single translation task. OCR, translation, Agent operations, and file artifacts should all be associated with the document and maintain their independent states.

## Current Structure

```text
BookDetailDialog                  Data and Actions Composition Layer
├─ BookDetailShell               Dialog, Close Behavior, Left and Right Sidebars
├─ CoverActionsPanel             Cover, Document Identity (Title/Author, displayed only here), and Available Reading Actions
└─ BookDetailRightTabs           Three Main Tabs; Navigation is fixed, Panels scroll independently
   ├─ BookDetailOverviewTab      Information Area (Metadata / Collection / Reading Status), Recent Activity, and Dangerous Actions
   ├─ BookDetailProcessingTab    OCR and Translation (two independent processing capabilities)
   ├─ BookDetailArtifactsTab     Source PDF and Task Artifacts
```

The `BookDetailDialog` can use hooks and delegate callbacks to child components, but should not directly initiate OCR, translation, artifact download, or Agent operation requests. Request orchestration should be handled by dedicated hooks or a library domain controller.

## Immutable States

1. `document_id` is the identifier for the details page; `job_id` is only the identifier for a specific processing task.
2. OCR and translation cannot share a single `pending/error/status`.
3. `active_job_id` should not be interpreted as the unique task for a document; `useDocumentJobs` should be used to select the latest OCR and translation tasks, respectively.
4. Switching tabs should not cancel shared runtime subscriptions or lose the state of the processing form.
5. After a task is successful, only the bookshelf card associated with the current document should be updated, and duplicate documents should not be inserted.
6. All file artifacts should be placed in the `BookDetailArtifactsTab`, and not scattered in the "More" section or status cards.
7. Document deletion should be initiated from the "Dangerous Actions" area at the bottom of the overview, and running tasks should be protected (409, indicating that the task must be cancelled first).
8. Idle, completed, and failed states should use concise summaries; only running tasks should expand the progress stage. Failure summaries should go directly to the diagnostics tab.
   When translation is complete and no tasks are running, the three-step progress indicator should be hidden. All "Retry" actions (re-render / re-translate / re-OCR) should be grouped in the "Retry" button in the card header. Clicking it will display a list of options sorted from least to most expensive, with settings (engine, OCR page numbers) next to their respective buttons. The coverage bar should only appear when not all pages have been loaded, and task records are hidden by default.
9. Only the three main tabs ("Overview / Processing / Artifacts") should be displayed in the right sidebar. Less frequently used management features should be placed in the overview section, and no new top-level tabs should be added.
10. The tab navigation should be fixed, and the active panel should scroll independently. On narrow screens, the right sidebar should not be inaccessible due to a full cover image.

The following structure is used for frontend processing states:

```ts
type BookDetailProcessingState = {
  ocr: {
    job: JobSummary | null;
    status: "idle" | "queued" | "running" | "succeeded" | "failed";
    pending: boolean;
    error: string;
  };
  translation: {
    job: JobSummary | null;
    status: "idle" | "queued" | "running" | "succeeded" | "failed";
    pending: boolean;
    error: string;
  };
};
```

## Implemented: Document OCR

The frontend does not download the source PDF and re-upload it, nor does it read the backend's internal `upload_id`. Currently using:

```http
POST /api/v1/documents/:document_id/ocr
GET  /api/v1/documents/:document_id/jobs
```

The first endpoint associates the already saved upload from the backend with a new OCR task; the second endpoint returns all tasks for the document and clearly indicates the `workflow`. The boundaries of the current component:

- `useBookDetailOcr`: Only manages OCR page numbers, submission status, and errors.
- `useDocumentJobs`: Fetches the document's task history initially, checks against the document-scoped list every 2 seconds, and subscribes to the shared `currentJobStore` to get the real-time status of the current task.
- The "Progress" page consists of four layers: a status header (`ProcessingHeader`), buttons on the right (`ProcessingHeadTools`), a HUD bar (`ProcessingHud`) (a small progress ring, total time, model, tokens; numbers and pipeline stages are calculated by `tabs/processing-hud-model.ts`), and a details area (`ProcessingDetails`) (error messages (`JobFailureCard`), editing section, activity (`ProcessingActivity`));
  The buttons on this page are only available here and in the ↻ buttons on the pipeline stages (real-time translation / details / cancel, continue from breakpoint, translate the entire book / only do OCR / specify page number);
  The pipeline (`ProcessingPipelineRail`) consists of a logo with an icon for each stage, with labels below indicating usage time, page number, model, and tokens; the full sentence is displayed on hover and screen reader.
  The result operation row. The main button for a paused translation task is located in `stopped-translation.tsx` and follows the continuation plan.

OCR/translation submission responses must be immediately `upserted` to the optimistic map to avoid losing state if the initial document task query has not yet seen the new task. Temporary entries should be immediately removed from the server-side list when the same `job_id` appears. The latest task should be strictly selected based on `created_at`, and older failed tasks should not overwrite newly submitted tasks. After the shared runtime enters the final state, the hook immediately performs an extra check of the list. A successful revision simultaneously refreshes the document details and invalidates the artifact list. The workflow identity for the same `job_id` must remain unchanged, and runtime/list refreshes can only advance its state.

Re-processing existing translation tasks does not use `POST /documents/:id/translate` to guess the capabilities, but reads `GET /jobs/:job_id/actions`: "Retry Translation" is displayed when translation is retriable, and "Re-render" is displayed when the translation artifact is available. Clicking it will call `POST /jobs/:job_id/actions/retry-stage` unified, and a new job will be immediately written to `useDocumentJobs` and handed over to the shared runtime. If the backend marks `danger=true`, the frontend must confirm twice before submitting `ambiguous_request_policy=accept_duplicate_risk`.

The next step is to integrate the cancellation action and the artifact manifest into these two processing cards. Actions should still be injected via the library controller, and display components should not directly import APIs.

## File and Artifact Center

The `BookDetailArtifactsTab` is a document-level orchestration shell, and only after the user switches to the "Artifacts" tab will the file manifest for completed tasks be read one by one (`/jobs/:id/files` - the API package `fetchJobArtifactsManifest` transforms it into an artifact list, and the filename is changed back to `artifact_key`). Running tasks will not preempt the manifest. The manifest will be re-read when the task status or `updated_at` changes. Downloads continue to use `fetchProtected` and the shared save process, so the local API key will not be appended to the URL.

```text
BookDetailArtifactsTab
├─ useBookDetailArtifactCenter   Manifest lazy loading, authenticated download, and local error/busy states
├─ buildArtifactCenterSections  Pure normalization; only receives backend ready + resource URL items
└─ ArtifactCenterView           Grouped list and preview/download actions
```

The current actual groups:

- Original file: `DocumentRecord.source_pdf_url`, supports reading the source document and authenticated download.
- OCR and structured data: Markdown, standardized documents, etc. from the OCR job manifest.
- Translation and reading: PDF translations, comparison PDFs, Markdown, and task packages from the book/translate job manifest.
- Diagnostics and reports: Files registered in the manifest, such as reports/summaries/diagnostics.
- Agent versions: Normalized model supports candidate/submitted versions, but the details page does not fabricate or guess data.

The display component only consumes `ArtifactCenterSection[]` and does not judge the backend URL or task type. File generation time and size, and attempt are only displayed when the fields exist in the backend; placeholders are not used when fields are missing.

### Backend Gaps

1. There is no aggregated view of all OCR/translation artifacts for a `document_id` (the bookshelf details `LibraryBookDetailView.artifacts` is just an array of individual tasks, and endpoint 2026-10-19 has been removed). The frontend must first read the document jobs and then read the manifest for each job.
2. The manifest has `updated_at` and `size_bytes`, but the current `JobArtifactItemView` and `JobListItemView` do not have the `attempt` field. The frontend only maintains forward compatibility for display.
3. Agent operations can only be enumerated by `conversation_id`, and there is no document-scoped list. Also, `DocumentRecord.active_version_id` does not have a corresponding version history/download address. Therefore, the details page does not currently display Agent candidates or submitted versions until the backend provides document-level secure projection.
4. Structured job diagnostics are a separate endpoint and are not downloadable artifacts. Currently, only diagnostic/report files that are actually registered in the registry are displayed, and error messages are not disguised as artifacts.

## Testing Requirements

- Component tests should fix the IDs and affiliations of the three tabs.
- OCR and translation statuses must be tested separately to prevent one task from covering another task.
- The file tab test should only verify the normalized artifact list and action callbacks.
- It must be verified that the bookshelf is updated in place by `document_id` when a task is successfully submitted.
- All new APIs should be created with types and clients in `frontend/packages/api` first, and then injected through the composition port.