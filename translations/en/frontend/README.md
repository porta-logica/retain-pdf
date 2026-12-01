> English translation of [frontend/README.md](../../../../../frontend/README.md). The Chinese original is authoritative.

# Frontend and Client-Side

- `web/`: Web interface entry point.
- `desktop/`: Electron main process, host, and client-side packaging.
- `packages/`: Shared UI components, Reader, HTTP client, and display models for the frontend.

The cross-platform protocol originates from the root directory `contracts/` and is not implemented by importing code from the backend.
The workspace and lock file are managed centrally at the repository root.  Building is performed using `npm run build:web`.
See the project testing documentation [Project Testing Instructions](../tests/README.md) for testing entry points.