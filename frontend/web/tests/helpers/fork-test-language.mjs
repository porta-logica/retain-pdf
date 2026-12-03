// Fork only (porta-logica/retain-pdf): upstream's tests assert Chinese UI text. Run every test in the zh-CN UI,
// whose catalog keeps upstream's wording, so screens moved to the message catalog do not break them and the
// upstream test files stay unchanged (no conflicts in the weekly sync). Fork tests that check English or German
// call setLanguage() themselves. Loaded by register-jsx.mjs.
const i18n = await import("../../src/platform/i18n/index.ts");
await i18n.setLanguage("zh-CN");
