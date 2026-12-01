> English translation of [frontend/desktop/src/runtime/README.md](../../../../../../frontend/desktop/src/runtime/README.md). The Chinese original is authoritative.

This directory contains the runtime environments for the desktop platform.

Layout:

- `shared/fonts/`
- `shared/typst-packages/`
- `windows/python/`
- `windows/typst/`
- `linux/python/`
- `linux/typst/`
- `mac/python/`
- `mac/typst/`

The `frontend/desktop/scripts/prepare-app.mjs` script reads the platform runtimes from this directory structure.

Exception:

- `frontend/desktop/src/runtime/mac/python/bin/python3` must exist before packaging.
- The macOS bundles also include `frontend/desktop/src/runtime/mac/python/Frameworks/Python.framework`, so the packaged `python3` does not depend on a system-level Python.framework.
- The GitHub macOS release workflow assembles this runtime on the macOS runner.