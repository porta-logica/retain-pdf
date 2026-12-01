> English translation of [resources/README.md](../../../../../resources/README.md). The Chinese original is authoritative.

# Resources

This directory stores brand assets, animations, sample data, and design references at the repository level. It does not contain backend source code or runtime directories.

## Categories

- `brand/`: Logos, QR codes, and promotional images.
- `animations/`: Loading and transition animations.
- `samples/`: Small, publicly accessible test inputs.
- Design reference materials have been moved to `experiments/claude-design/` and are not intended as a production frontend entry point.
- OCR reference documentation has been moved to `docs/reference/ocr/`.
- `fonts/`: Default typesetting fonts and redistribution licenses.
- `runtime/`: A reserved directory for archiving resources; do not submit credentials or large, regeneratable binaries here.
- `misc/`: Existing uncategorized resources, temporarily retained; new files should be categorized by owner and this directory should not be expanded.

## Current Source Code and Runtime Resource Locations

- Backend source code: [`backend/`](../backend/README.md)
- Web application: `frontend/web/`
- Reader package: `frontend/packages/reader/`
- Docker / Deployment infrastructure: `ops/deployment/` and `ops/release/`
- Fonts: `resources/fonts/`
- Windows Typst runtime metadata: `ops/deployment/typst/win32/`
- Task data: Existing runtime directories will not be migrated in this iteration; refer to the actual runtime configuration.

Do not place source code back into the old `services/` or `apps/` paths. Backend build artifacts, such as those in the `target/` directory, can be regenerated and should be ignored. Runtime data and model/OCR keys should also not be submitted to the `resources/` directory.