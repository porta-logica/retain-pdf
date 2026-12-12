export type DomainTranslator = (key: string, params?: Record<string, string | number>) => string | null | undefined;
/** Plug in a translate function (null to remove it). It returns null/undefined/the key for unknown keys. */
export declare function setDomainTranslator(fn: DomainTranslator | null): void;
/** Text for `key`; the original Chinese `fallback` when no translator is set or the key is unknown. */
export declare function dt(key: string, fallback: string, params?: Record<string, string | number>): string;
