"""stage spec in ``credential_ref``：spec No real existence key，Just write the citations，It is injected by the environment at runtime.

Translation,OCR、 Rendering pre-processing should be done according to this writing style，Therefore, I put it in the bottom of the package.
"""

from __future__ import annotations

import os


def resolve_credential_ref(credential_ref: str) -> str:
    ref = (credential_ref or "").strip()
    if not ref:
        return ""
    if ref.startswith("env:"):
        env_name = ref[4:].strip()
        if not env_name:
            raise RuntimeError("invalid credential_ref: missing env var name")
        return os.environ.get(env_name, "").strip()
    raise RuntimeError(f"unsupported credential_ref: {credential_ref}")
