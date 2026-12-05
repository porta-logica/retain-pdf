> English translation of [docs/ops/planning/api-reorg/20261017-内部读产物出口实现记录.md](../../../../../../docs/ops/planning/api-reorg/20261017-内部读产物出口实现记录.md). The Chinese original is authoritative.

# Internal Read Artifact Export Implementation Record

> Date: 2026-10-17
> Branch: `refactor/stored-artifact-exit` (following `main` at 63502203)
> Reason: [File Export Implementation Record](20261015-File%20Export%20Implementation%20Notes.md) - Item 2: "Not yet done" - Refactor the 12 files on the frozen list to use the new export mechanism.

## What was done

The `check_artifact_path_ownership` function ensures that artifact paths are only exported by the module that defines them.  As of 2026-10-15, 12 files were still directly using `storage_paths::resolve_*` functions. These files were listed in `KNOWN_ARTIFACT_PATH_READERS`, and the rule was "only subtract, not add." This change refactors all 12 files, and the list has now been cleared.

**Why not directly change to using `open`:**  The external download export function `JobDownloads::open` performs three actions:
- Generates derived artifacts on demand (e.g., a "side-by-side" version, Word document, preview image).
- Linearizes the PDF.
- Includes the download filename.

None of these are needed for internal reads. For example, when reading the translation manifest, the Python process needs the path to the translated PDF. Therefore, a narrow export function was added that only answers the question "Where is this artifact located?":

```rust
// Task package files/downloads/stored.rs, facade export
pub enum StoredFile {
    SourcePdf, TranslatedPdf, OcrMarkdown, OcrImagesDir,
    NormalizedDocument, NormalizationReport,
    TranslationManifest, TranslationDebugIndex, TranslationRequestJournal,
}
pub fn stored_path(job: &JobSnapshot, data_root: &Path, file: StoredFile) -> Option<PathBuf>
```

- It is located under the download module `files/downloads/`, which is already an export module, so no new export rules are required.
- The mapping from artifact name to location is defined only in this one place. Elsewhere, only the artifact name is needed, without needing to know the `resolve_*` functions or the storage rules.
- When the pipeline layout changes in the future, only `storage_paths` and this one file need to be updated.
- **No change in semantics:** The function returns the same result as the original `resolve_*` function. The caller still determines whether the file exists and whether it is a file.  The filtering rules remain the same.
- Some code previously only checked if the path could be parsed, not whether the file existed (e.g., the cover image address was provided even if the original file was not registered).  Changing to a check for existence would change the behavior, so this change preserves the existing behavior.

For each of the 12 modified files, the change was from `resolve_X(job, data_root)` to `stored_path(job, data_root, StoredFile::X)`.

| Package | File | Artifact Read |
|---|---|---|
| Task | `actions/translation_request_recovery.rs` | Translation request journal |
| Task | `files/readiness.rs` | Translated PDF, original Markdown (readiness status) |
| Task | `presentation/helpers.rs` | Original PDF (cover image address provided only if the original file exists) |
| Task | `progress/live_translation.rs` | Normalized document |
| Task | `reader/reader_regions/artifacts.rs` | Translation manifest, normalized document, OCR image directory |
| Task | `reader/reader_regions/metadata.rs` | Original PDF, translated PDF |
| Task | `summary_loaders/shared.rs` | Normalization report, translation manifest |
| Task | `translations/artifacts.rs` | Translation manifest, translation debug index |
| Task | `translations/revision.rs` | Translation manifest |
| Book | `book_projection.rs` | Original PDF |
| Book | `metadata_suggestions.rs` | Normalized document |
| Book | `merge/sources.rs` | Translated PDF, normalized document |

The book package uses the facade provided by the task package, which is an allowed dependency direction (book -> task).

## Architecture Review

- `KNOWN_ARTIFACT_PATH_READERS` was changed to an empty set. Following the precedent of the "ring of services" rule:
  - The list was kept, and the "only subtract, not add" logic was preserved.
  - An assertion was added to verify that the list is empty, and that `stored.rs` can be used to resolve the path.
- The error message was updated to first point to `stored_path`, and then to the external `open` function and the artifact manifest.
- Intentional violations were added to the real code: The `readiness.rs` file in the task package and the `collections.rs` file in the book package directly call `resolve_*`, and both generate errors.
- The test code can still directly use `resolve_*`, as the rules are not enforced in tests.

## How to ensure no change in behavior

- Only the calling entry point was changed in the function body; the parameters, filtering conditions, and error handling remain the same.
- No changes were made to the three snapshots, so the total number of tests remains the same (see development log).

## Next steps

Step 8 of the packaging plan: Interface registration table + automatic generation of the interface directory.