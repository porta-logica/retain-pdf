import { t } from "@/platform/i18n/index.js";
// 文档域的友好错误文案（纯函数，无副作用）。

export type ErrorLike = {
  message?: string;
  status?: number;
  errorCode?: string;
  reason?: string;
} | string | null | undefined;

// 翻译失败的友好文案:后端最常见的失败是"没配 OCR/翻译凭据"
// (如 paddle_token is required),原文对用户没意义,给一句可操作提示;其余
// 错误至少把后端消息透出来(不再静默)。
export function friendlyTranslateError(error: ErrorLike, { reusingOcr = false } = {}): string {
  const message = typeof error === "string" ? error : `${error?.message || error || ""}`;
  const errorCode = typeof error === "object" && error
    ? `${error.errorCode || error.reason || ""}`.trim()
    : "";
  const structured = `${errorCode} ${message}`;
  if (/OCR_PAGE_COVERAGE_MISMATCH/i.test(structured)) {
    return t("library.error.ocr_pages_missing");
  }
  if (/OCR_(?:JOB_NOT_FOUND|JOB_NOT_SUCCEEDED|ARTIFACT_MISSING|ARTIFACT_NOT_REUSABLE)/i.test(structured)) {
    return t("library.error.ocr_not_reusable");
  }
  const credentialish = /(token|key|凭据|令牌|密钥|credential)/i.test(message);
  const missing = /(required|需要|缺|未配置|not configured|missing)/i.test(message);
  if (credentialish && missing) {
    return reusingOcr
      ? t("library.error.translate_needs_api")
      : t("library.error.translate_needs_credentials");
  }
  return message || t("library.error.translate_failed");
}

// 删除被拒（409）有两种：还有排队或运行中的任务（后端原文是英文的 "pass force=true"，没有 reason），
// 或者删单个任务时别的任务还在用它的产物（reason = job_has_dependents，比如换字体重排出的任务）。

export function friendlyDocumentDeleteError(error: ErrorLike): string {
  const message = typeof error === "string" ? error : `${error?.message || error || ""}`;
  const status = typeof error === "object" && error ? error.status : undefined;
  const reason = typeof error === "object" && error ? `${error.reason || ""}`.trim() : "";
  if (reason === "job_has_dependents") {
    return t("library.error.delete_blocked_dependents");
  }
  if (status === 409 || message.includes("(409)")) {
    return t("library.error.delete_blocked_active");
  }
  return message || t("library.error.delete_failed");
}
