// Fork only: book details in English and German (upstream's book-detail tests run in zh-CN and check the
// original wording). Texts must follow the UI language and contain no Chinese in en/de.
import test from "node:test";
import assert from "node:assert/strict";

const i18n = await import("../../src/platform/i18n/index.ts");
const artifacts = await import("../../src/features/book-detail/domain/artifact-classification.ts");
const coverage = await import("../../src/features/book-detail/domain/translation-coverage.ts");
const failure = await import("../../src/features/book-detail/domain/job-failure-model.ts");

const CJK = /[一-鿿]/;
const samples = () => [
  artifacts.labelFor({ artifact_key: "translated_pdf", file_name: "x.pdf" }),
  artifacts.labelFor({ artifact_key: "source_pdf", file_name: "x.pdf" }),
  coverage.formatDuration("2026-12-01T10:00:00Z", "2026-12-01T10:03:20Z"),
];

test("book-detail texts follow the UI language", async () => {
  await i18n.setLanguage("zh-CN");
  const zh = samples();
  assert.ok(zh.some((s) => CJK.test(s)), `zh-CN keeps the original Chinese: ${zh}`);
  for (const lng of ["en", "de"]) {
    await i18n.setLanguage(lng);
    const out = samples();
    assert.ok(out.every((s) => !CJK.test(s)), `${lng}: no Chinese left in ${JSON.stringify(out)}`);
    assert.notDeepEqual(out, zh);
  }
  await i18n.setLanguage("zh-CN");
});

test("every book_detail key exists in all three languages with the same placeholders", async () => {
  const { RESOURCES } = await import("../../src/platform/generated/i18n-catalogs.ts");
  const keys = Object.keys(RESOURCES.en).filter((k) => k.startsWith("book_detail."));
  assert.ok(keys.length > 500);
  for (const k of keys) {
    for (const lng of ["de", "zh-CN"]) {
      assert.ok(RESOURCES[lng][k] !== undefined, `${lng} misses ${k}`);
      const names = (s) => [...s.matchAll(/\{(v\d+)\}/g)].map((m) => m[1]).sort().join();
      assert.equal(names(RESOURCES[lng][k]), names(RESOURCES.en[k]), `${lng} ${k}: placeholders differ`);
    }
    assert.ok(!CJK.test(RESOURCES.en[k]), `en ${k} still Chinese: ${RESOURCES.en[k]}`);
  }
});
