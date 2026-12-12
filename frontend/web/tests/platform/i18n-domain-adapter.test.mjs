// Fork only: the real startup file registers a working translator for the domain package.
import test from "node:test";
import assert from "node:assert/strict";

const i18n = await import("../../src/platform/i18n/index.ts");
await import("../../src/app/bootstrap/job-domain-adapters.ts");
const domain = await import("@retainpdf/domain");

test("job-domain-adapters registers the translator: domain labels follow the UI language", async () => {
  await i18n.setLanguage("en");
  assert.equal(domain.statusStageLabel("render"), "Rendering");
  await i18n.setLanguage("zh-CN");
  assert.equal(domain.statusStageLabel("render"), "渲染");
});
