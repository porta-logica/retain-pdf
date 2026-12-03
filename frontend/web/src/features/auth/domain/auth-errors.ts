// Login / password / account-management errors and checks (backend codes: AuthRequestError.code).
import { errorMessage } from "@/platform/i18n/errors.js";
import { t } from "@/platform/i18n/index.js";

export const MIN_PASSWORD_LENGTH = 8;
export const USERNAME_PATTERN = /^[A-Za-z0-9._-]{3,32}$/;

/**
 * Login, password and account-management errors as text in the UI language. The catalog key comes from the
 * backend's `error.code` / `details.reason` (see @/platform/i18n/errors.ts); `fallback` is the caller's
 * action-specific text for errors without a catalog entry.
 */
export function authErrorText(error: unknown, fallback?: string): string {
  return errorMessage(error, fallback);
}

export function passwordProblem(next: string, confirm: string): string {
  if (next.length < MIN_PASSWORD_LENGTH) return t("auth.validation.new_password_too_short", { min: MIN_PASSWORD_LENGTH });
  if (next !== confirm) return t("auth.validation.new_password_mismatch");
  return "";
}
