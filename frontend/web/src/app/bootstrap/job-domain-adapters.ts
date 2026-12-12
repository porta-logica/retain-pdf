import {
  configureDefaultArtifactRuntimePort,
  configureDefaultArtifactUrlConfigPort,
} from "@retainpdf/domain/job";
import { setDomainTranslator } from "@retainpdf/domain";
import { apiBase } from "@/platform/config/runtime.js";
import { i18n } from "@/platform/i18n/index.js";
import { getUploadState } from "@/features/ingest/domain.js";

// The domain package owns artifact naming and URL rules. The web host owns the
// live upload store and runtime API configuration, so wire those capabilities
// before any page composition reads the package defaults.
configureDefaultArtifactRuntimePort({
  getUploadSnapshot: () => {
    const snapshot = getUploadState();
    return {
      uploadId: snapshot.uploadId,
      uploadedFileName: snapshot.uploadedFileName,
      uploadedPageCount: snapshot.uploadedPageCount,
      uploadedBytes: snapshot.uploadedBytes,
      appliedPageRange: snapshot.appliedPageRange,
      submitBusy: snapshot.submitBusy,
    };
  },
});

configureDefaultArtifactUrlConfigPort({
  resolveApiBase: apiBase,
});

// Fork only: the domain package's texts (status labels, progress, diagnostics) come from the message catalog
// (locales/*/domain.json). Unknown keys return null, so the package falls back to its own Chinese text.
// Keys come from the package at runtime, so `t` is called with a plain string key.
const translate = i18n.t.bind(i18n) as unknown as (key: string, options?: Record<string, string | number>) => string;
setDomainTranslator((key, params) => (i18n.exists(key) ? translate(key, params) : null));
