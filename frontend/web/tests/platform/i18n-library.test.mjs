// Fork only: the library screen in English and German (upstream's library tests run in zh-CN, see
// tests/helpers/fork-test-language.mjs). Checks that labels follow the UI language, also after switching.
import test from "node:test";
import assert from "node:assert/strict";

const i18n = await import("../../src/platform/i18n/index.ts");
const { deriveLibraryPageState } = await import("../../src/features/library/domain/library-page-state.ts");
const { resolveLibraryReadPresentation } = await import("../../src/features/library/domain/card/library-card-semantics.ts");
const { libraryCardBadge } = await import("../../src/features/library/domain/card/library-card-badge.ts");
const { friendlyDocumentDeleteError } = await import("../../src/features/library/domain/documents/error-messages.ts");
const { STATUS_FILTERS } = await import("../../src/features/library/ui/page/LibraryFilterMenu.tsx");
const { READING_STATUS_META } = await import("../../src/features/library/ui/island/view-model.ts");

test("empty states follow the UI language", async () => {
  await i18n.setLanguage("en");
  assert.equal(deriveLibraryPageState({ items: [], query: "" }).emptyMessage, "No recent jobs yet");
  assert.equal(deriveLibraryPageState({ items: [], query: "kant" }).emptyMessage, "No matching books");
  await i18n.setLanguage("de");
  assert.equal(deriveLibraryPageState({ items: [], query: "" }).emptyMessage, "Noch keine Aufträge");
});

test("read button, badges and delete errors", async () => {
  await i18n.setLanguage("en");
  assert.equal(resolveLibraryReadPresentation({ document_id: "d1" }).label, "Read original");
  assert.equal(libraryCardBadge({ job_id: "j1", status: "failed" })?.label, "Failed");
  assert.equal(friendlyDocumentDeleteError({ status: 409, message: "x", reason: "job_has_dependents" }),
    "Other jobs use this job's results (e.g. versions re-rendered with another font); delete those first.");
  await i18n.setLanguage("de");
  assert.equal(resolveLibraryReadPresentation({ document_id: "d1" }).label, "Original lesen");
});

test("module-level option lists are translated when read, not when loaded", async () => {
  await i18n.setLanguage("en");
  assert.deepEqual(STATUS_FILTERS.map((f) => f.label), ["All", "Saved only", "OCR only", "Translated", "Processing", "Failed"]);
  assert.equal(READING_STATUS_META.reading.label, "Reading");
  await i18n.setLanguage("de");
  assert.equal(STATUS_FILTERS[0].label, "Alle");
  assert.equal(READING_STATUS_META.reading.label, "Am Lesen");
});

test("pseudo-locale marks every library text", async () => {
  await i18n.setLanguage("xx");
  assert.equal(resolveLibraryReadPresentation({ document_id: "d1" }).label, "[!! Read original !!]");
  assert.ok(STATUS_FILTERS.every((f) => f.label.startsWith("[!! ")));
});
