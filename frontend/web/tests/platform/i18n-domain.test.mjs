// Fork only: the shared domain package's texts follow the UI language once the web app registers its translator
// (src/app/bootstrap/job-domain-adapters.ts); without a translator the package keeps its Chinese texts.
import test from "node:test";
import assert from "node:assert/strict";

const i18n = await import("../../src/platform/i18n/index.ts");
const domain = await import("@retainpdf/domain");
const job = await import("@retainpdf/domain/job");

test("without a translator the package keeps its original Chinese texts", () => {
  domain.setDomainTranslator(null);
  assert.equal(domain.summarizeStatus("queued"), "任务已提交，等待后端开始处理。");
  assert.equal(domain.statusStageLabel("translate"), "翻译");
});

test("with the web app's translator the texts follow the UI language", async () => {
  domain.setDomainTranslator((key, params) => (i18n.i18n.exists(key) ? i18n.i18n.t(key, params) : null));
  await i18n.setLanguage("en");
  assert.equal(domain.summarizeStatus("queued"), "Job submitted, waiting for the backend to start.");
  assert.equal(domain.statusStageLabel("translate"), "Translation");
  assert.equal(job.JOB_STATUS_LABELS.running, "Processing", "module-level constants are translated when read");
  assert.equal(job.formatRuntimeDuration(3_725_000), "1 h 2 min 5 s");
  await i18n.setLanguage("de");
  assert.equal(domain.statusStageLabel("failed"), "Fehlgeschlagen");
  assert.equal(job.JOB_STATUS_LABELS.queued, "In der Warteschlange");
  await i18n.setLanguage("zh-CN");
  assert.equal(domain.summarizeStatus("queued"), "任务已提交，等待后端开始处理。", "zh-CN catalog keeps the original wording");
  domain.setDomainTranslator(null);
});
