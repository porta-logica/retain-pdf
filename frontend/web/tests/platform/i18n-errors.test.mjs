// API errors -> catalog text (docs/ops/planning/i18n/20261201-i18n-error-reasons.md):
// error.code / details.reason pick the key, details fill the placeholders, the Chinese message is not parsed.
import test from "node:test";
import assert from "node:assert/strict";

const i18n = await import("../../src/platform/i18n/index.ts");
const { errorMessage, errorKey } = await import("../../src/platform/i18n/errors.ts");

const apiError = (status, code, details = {}, message = "后端的中文说明") =>
  Object.assign(new Error(message), { status, code, details });

test("code picks the key; details fill the placeholders", async () => {
  await i18n.setLanguage("en");
  assert.equal(errorMessage(apiError(400, "INVITE_USED_UP")), "This invite code has been used up.");
  assert.equal(
    errorMessage(apiError(402, "PAGE_QUOTA_EXCEEDED", { required_pages: 12, balance: 3 })),
    "Not enough pages: this needs 12, 3 left. Please contact an administrator.",
  );
  assert.equal(
    errorMessage(apiError(400, "INVALID_INVITE_INPUT", { field: "note", max: 200 })),
    "The note can have at most 200 characters.",
  );
  assert.equal(
    errorMessage(apiError(400, "INVALID_OCR_PROVIDER", { allowed: ["mineru", "paddle"] })),
    "The OCR provider must be one of: mineru, paddle.",
  );
  assert.equal(
    errorMessage(apiError(400, "INVALID_SETTING", { field: "base_url", max_chars: 512 })),
    "The API address is too long (at most 512 characters) or contains invalid characters.",
  );
});

test("derived values: retry_after_secs becomes minutes", async () => {
  await i18n.setLanguage("de");
  assert.equal(
    errorMessage(apiError(429, "TOO_MANY_ATTEMPTS", { retry_after_secs: 290 })),
    "Zu viele Versuche. Bitte in 5 Minuten erneut versuchen.",
  );
  assert.equal(errorMessage(apiError(429, "TOO_MANY_ATTEMPTS")), "Zu viele Versuche. Bitte später erneut versuchen.");
});

test("reason-specific key wins over the code key", async () => {
  await i18n.setLanguage("en");
  i18n.i18n.addResource("en", "translation", "errors.CONFLICT", "Conflict.");
  i18n.i18n.addResource("en", "translation", "errors.CONFLICT.job_active", "The job is still running.");
  assert.equal(errorKey(apiError(409, "CONFLICT", { reason: "job_active" })), "errors.CONFLICT.job_active");
  assert.equal(errorMessage(apiError(409, "CONFLICT", { reason: "job_active" })), "The job is still running.");
  assert.equal(errorMessage(apiError(409, "CONFLICT", { reason: "unknown_reason" })), "Conflict.");
});

test("zh-CN UI shows the backend's Chinese message first (upstream behaviour)", async () => {
  await i18n.setLanguage("zh-CN");
  assert.equal(errorMessage(apiError(400, "INVITE_USED_UP", {}, "这个邀请码已经用完了")), "这个邀请码已经用完了");
  assert.equal(errorMessage(apiError(400, "INVITE_USED_UP", {}, "invite used up")), "这个邀请码已经用完了。");
});

test("unknown codes: Chinese message only in the zh-CN UI, else fallback / http status / generic", async () => {
  const unknown = apiError(400, "SOMETHING_NEW", {}, "某个新的中文说明");
  await i18n.setLanguage("en");
  assert.equal(errorMessage(unknown, "Saving failed."), "Saving failed.");
  assert.equal(errorMessage(unknown), "The request was not accepted.");
  assert.equal(errorMessage(apiError(403, "SOMETHING_NEW"), "Saving failed."), "You do not have permission to do this.");
  assert.equal(errorMessage({}), "The operation failed. Please try again later.");
  await i18n.setLanguage("zh-CN");
  assert.equal(errorMessage(unknown, "保存失败。"), "某个新的中文说明");
});

test("missing placeholder values never show a broken text", async () => {
  await i18n.setLanguage("en");
  assert.equal(errorMessage(apiError(400, "INVALID_PAGE_DELTA"), "Granting failed."), "Granting failed.");
});

test("network failures", async () => {
  await i18n.setLanguage("en");
  assert.equal(errorMessage(new TypeError("Failed to fetch")), "Cannot reach the server. Please try again later.");
});
