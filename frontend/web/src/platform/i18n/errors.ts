// API errors -> translated text (decision: docs/ops/planning/i18n/20261201-i18n-error-reasons.md).
//
// The backend's stable identifiers pick the catalog key; its Chinese `message` is never parsed:
//   1. errors.<error.code>.<details.reason>   when the error has a reason and the key exists
//   2. errors.<error.code>                    when the key exists
//   3. the Chinese `message` as-is            only in the zh-CN UI (more specific than any fallback)
//   4. errors.http.401 / 403                  (these say more than an action-specific fallback)
//   5. the caller's fallback text             e.g. "Sign-in failed. Please try again later."
//   6. errors.http.<status>, then errors.generic
// Network failures (fetch rejected) give errors.network.
//
// Message parameters are the fields of `error.details` (lists joined with ", "), plus a few derived values
// (see DERIVED). Catalog placeholders use the backend's field names: {min}, {max}, {balance}, {allowed}, …
import { getLanguage, i18n } from "./index.js";

/** What API clients put on their errors (`AuthRequestError` and friends). */
export type ApiErrorLike = {
  status?: number;
  code?: string;
  message?: string;
  details?: Record<string, unknown>;
};

type Params = Record<string, string | number>;

const HAS_CJK = /[一-鿿]/;
const NETWORK_MESSAGE = /failed to fetch|networkerror|load failed/i;
const UNFILLED = /\{[A-Za-z_][A-Za-z0-9_]*\}/;

/** Values the catalog needs but the backend sends in another form. */
const DERIVED: Record<string, (details: Record<string, unknown>) => Params> = {
  TOO_MANY_ATTEMPTS: (details) => {
    const secs = Number(details.retry_after_secs) || 0;
    return { minutes: secs > 0 ? Math.max(1, Math.ceil(secs / 60)) : 0 };
  },
};

function toParams(details: Record<string, unknown>): Params {
  const params: Params = {};
  for (const [name, value] of Object.entries(details)) {
    if (typeof value === "string" || typeof value === "number") params[name] = value;
    else if (typeof value === "boolean") params[name] = String(value);
    else if (Array.isArray(value)) params[name] = value.map(String).join(", ");
  }
  return params;
}

/** Translate `key` if it exists and every placeholder it needs could be filled; otherwise null. */
function tryTranslate(key: string, params: Params): string | null {
  if (!i18n.exists(key)) return null;
  try {
    const text = i18n.t(key, params) as string;
    // ICU leaves "{max}" in the text when the value is missing (e.g. an older backend): not usable then.
    return text && text !== key && !UNFILLED.test(text) ? text : null;
  } catch {
    return null; // e.g. a placeholder the backend did not send
  }
}

export function isNetworkError(error: unknown): boolean {
  const message = `${(error as { message?: string } | null)?.message || ""}`;
  return error instanceof TypeError || NETWORK_MESSAGE.test(message);
}

/** The catalog key this error maps to, or null (exported for tests and diagnostics). */
export function errorKey(error: unknown): string | null {
  const e = (error || {}) as ApiErrorLike;
  const code = `${e.code || ""}`.toUpperCase();
  if (!code) return null;
  const reason = typeof e.details?.reason === "string" ? e.details.reason : "";
  if (reason && i18n.exists(`errors.${code}.${reason}`)) return `errors.${code}.${reason}`;
  return i18n.exists(`errors.${code}`) ? `errors.${code}` : null;
}

/** Text for an API error, in the current UI language. `fallback` is the caller's action-specific text. */
export function errorMessage(error: unknown, fallback?: string): string {
  if (isNetworkError(error)) return i18n.t("errors.network") as string;
  const e = (error || {}) as ApiErrorLike;
  const details = e.details && typeof e.details === "object" ? e.details : {};
  const code = `${e.code || ""}`.toUpperCase();
  const params = { ...toParams(details), ...(DERIVED[code]?.(details) ?? {}) };

  const key = errorKey(e);
  const known = key ? tryTranslate(key, params) : null;
  if (known) return known;
  if (getLanguage() === "zh-CN" && e.message && HAS_CJK.test(e.message)) return e.message;
  if (e.status === 401 || e.status === 403) {
    const auth = tryTranslate(`errors.http.${e.status}`, params);
    if (auth) return auth;
  }
  if (fallback) return fallback;
  return (e.status && tryTranslate(`errors.http.${e.status}`, params)) || (i18n.t("errors.generic") as string);
}
