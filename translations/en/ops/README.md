> English translation of [ops/README.md](../../../ops/README.md). The Chinese original is authoritative.

# Operations and Delivery

- `development/`: Local environment setup and process startup. Use `python3 ops/development/dev_stack.py --help` to view the entry point; ensure compatibility with running data paths and environment variables.
  - `development/route_usage_report.py`: Reports usage of old endpoints. Check if anyone is still using the old endpoints before removing them. Stop the application before clearing the data. See [Old Endpoint Usage Report](../docs/ops/planning/api-reorg/20261017-old-URL-usage-report.md) for usage instructions.

## Two commands for local development

```
ops/development/dev.sh up --fast     Starts the stack (approximately 2 seconds; remove `--fast` after changes to Rust code)
npm run verify                       Runs verification (approximately 75 seconds)
```

### `dev.sh` - Starting and stopping the local stack

`dev_stack.py` only starts the backend. The static server needs to be started separately. There are a total of seven environment variables on both sides (the API key also needs to be extracted from `frontend/web/runtime-config.local.js`). `dev.sh` handles these and uses **nohup**: the process is not tied to the terminal session, so it won't be terminated when you close the window, and it will take a minute for `cargo` to start.

`up` will first `down`: if a port is already in use, it won't be able to start, and the error message "cannot start" often points to something else (there was once a `jobsd` checkout residual in 41002, causing 502/503 errors).

Supports `up` / `up --fast` / `up --same-origin` / `down` / `status` / `logs`.

The backend defaults to binding to `0.0.0.0`. When the key in `runtime-config.local.js` is still the default `dev-local-key`, `dev_stack.py` is not allowed to listen on non-local addresses; `up` will automatically revert to `127.0.0.1` and display a message. To specify an address, use `up --host <address>`. The static server still binds to `0.0.0.0`.

`up --same-origin` replaces the static server with `frontend/web/scripts/serve_same_origin.py`: it still serves the frontend, but also forwards `/api`, so the browser only needs to access one port (40001). This is useful for WSL2, where localhost forwarding fails on certain ports (40001 works, 41000 does not). It's not needed otherwise, as it adds an extra proxy hop. When using the same origin, `apiBase` is fixed to the current origin (the value in the configuration file is overridden), and the key is still read from `runtime-config.local.js` by `dev.sh` and injected during proxy forwarding.

### `npm run verify` - Run this after making changes

**No single command covers everything**, this is a common mistake:

| Command | `tsc` for packages | `tsc` for web | Unit tests | Bundle rebuild |
|---|---|---|---|---|
| `npm test` (in frontend/web) | ✅ | ❌ | ✅ | ❌ |
| `npm run typecheck` | ✅ | ✅ | ❌ | ❌ |
| `npm run build` | ✅ | ❌ | ❌ | ✅ |
| **`npm run verify`** | ✅ | ✅ | ✅ | ✅ |

Two real-world incidents:

- Only running `npx tsc -p tsconfig.json` (only covers `web/src`) caused type errors like `as never` in the packages to go unnoticed, which were only discovered after committing.
- Only running `npm test` (doesn't rebuild the bundle) meant that when verifying in the browser after making changes, you were still seeing the old output, almost leading to the conclusion that "it's fixed."

The `npm run verify` command in the root directory also includes `cargo check --workspace` (previously included `backend/ai`'s pytest, which was removed on 2026-11-03) - on average, a feature requires changes to 12 files across 2.6 languages, so running them separately will inevitably miss something.

**Does not include `cargo test`**: There are 5 PDF-related test cases that are red on the local machine (they are red even on the HEAD), including external toolchain dependencies. Including this command would cause it to fail permanently, which is not ideal. To run the full Rust tests, use `npm run test:api`.

- `release/`: Source archive and out-of-tree verification. The archive only includes committed HEADs, not credentials or local runtime data.
- `deployment/`: Docker, Nginx, and Typst deployment assets. This migration only changes paths, not the installation layout within the images.

Run `python3 ops/release/build_source_archive.py` in the repository root to generate a source archive with checksums, which is默认输出在 `backend/dist/`. The archive includes relative paths to the root Cargo workspace, `backend/`, `database/`, shared protocols, fonts, deployment and publishing tools, and test samples.

`python3 ops/release/check_standalone.py --compile-rust` constructs a temporary workspace from the committed source code to verify the layout, fonts, protocols, Python installation, and Rust compilation. This command requires access to available dependency sources, but does not invoke the model services.

Tool testing: `python3 -m pytest ops/development/tests ops/release/tests`. Development tools specific to individual services continue to be associated with those services.