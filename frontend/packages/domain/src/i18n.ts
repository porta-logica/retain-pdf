// Fork only (porta-logica/retain-pdf): translator slot for the package's user-visible texts.
//
// The package has no dependencies, so it cannot use the web app's i18n directly. The web app plugs its translate
// function in at startup (frontend/web/src/app/bootstrap/job-domain-adapters.ts). Without a translator — the reader
// app, upstream's tests, any other consumer — every text is the package's original Chinese, exactly as before.
// Keys live in locales/<language>/domain.json ("domain.*").

export type DomainTranslator = (key: string, params?: Record<string, string | number>) => string | null | undefined;

let translator: DomainTranslator | null = null;

/** Plug in a translate function (null to remove it). It returns null/undefined/the key for unknown keys. */
export function setDomainTranslator(fn: DomainTranslator | null): void {
  translator = fn;
}

/** Text for `key`; the original Chinese `fallback` when no translator is set or the key is unknown. */
export function dt(key: string, fallback: string, params?: Record<string, string | number>): string {
  const out = translator ? translator(key, params) : null;
  return out && out !== key ? out : fallback;
}
