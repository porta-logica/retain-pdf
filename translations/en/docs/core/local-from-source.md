> English translation of [docs/core/local-from-source.md](../../../../../docs/core/local-from-source.md). The Chinese original is authoritative.

# Running Locally from Source (No Docker / WSL2)

This method allows you to run the backend and frontend directly from the source code without using Docker or WSL2.  This document provides additional information regarding a common issue encountered when using WSL2: Windows browsers may not be able to access the backend ports running within the WSL environment.

## I. Execution Environment

| Component | Entry Point | Description |
|---|---|---|
| Startup/Shutdown | `ops/development/dev.sh` | Manages the two processes, injects seven environment variables, and uses `nohup` to keep them running in the background. |
| Backend | `ops/development/dev_stack.py` | Starts `rust_api` after running `uv sync` + `cargo build`, and `rust_api` manages `jobsd`. |
| Frontend | `frontend/web/scripts/serve_static.py` | Serves the static files from `frontend/web` (the `dist/` and `vendor/` directories have already been committed). |
| Frontend (Same Origin) | `frontend/web/scripts/serve_same_origin.py` | Used when running with `--same-origin`:  In addition to serving static files, it also proxies requests to the `/api` path to the backend. |

The `serve_same_origin.py` script reuses the static serving and caching headers from `serve_static.py`, but adds two additional features: proxying requests to `/api` and setting the `apiBase` to the current origin (otherwise, the browser would attempt to connect directly to the backend using the `:41000` address specified in the configuration file).

## II. Prerequisites

| Dependency | Version | Purpose |
|---|---|---|
| Rust | 1.70+ | Compiles the root Cargo workspace. |
| uv | Latest | Creates the `backend/.venv` environment, which is called by `dev_stack.py`. |
| Python | 3.11 ( `backend/pyproject.toml` requires `>=3.11,<3.12`) | Runs the `retainpdf-pipeline`. |
| Typst | 0.15.1 (consistent with the `.github/actions/setup-test-typst` file used in CI) | Renders and rearranges PDF files. |
| Node.js | 22 (consistent with the CI workflows) | Only used when rebuilding the frontend. |
| lsof | - | Used by `dev.sh down` and `status` to find processes by port. |

Typst must be located in the `PATH` or its executable must be specified using the `TYPST_BIN` environment variable; otherwise, the pipeline will fail to render.

## III. Startup

```bash
ops/development/dev.sh up            # Initial startup, or after modifying Rust code (triggers a `cargo build`)
ops/development/dev.sh up --fast     # Skips the build process; useful when only modifying the frontend.
ops/development/dev.sh status        # Displays port status and health information.
ops/development/dev.sh logs          # Shows logs.
ops/development/dev.sh down          # Shuts down the services.
```

`dev.sh` requires the file `frontend/web/runtime-config.local.js` to exist and contain a value for `xApiKey`. It reads this key and exports it as `RUST_API_KEYS` to the backend. If this file is missing, the `up` command will exit with an error.

```bash
cp frontend/web/runtime-config.local.example.js frontend/web/runtime-config.local.js
# Then, replace the placeholder value of xApiKey with the value required by the backend.
```

The `up` command first runs `down` (to release any ports that might be occupied, and to avoid errors), and then runs both processes in the background using `nohup` and `disown`, so that they will continue to run even after the terminal is closed.

When the default key (`dev-local-key`) is used, the backend will refuse to listen on non-localhost addresses. In this case, `dev.sh up` will automatically configure the backend to only bind to `127.0.0.1` (with a corresponding message).  To access the backend from other machines or from a Windows machine, you need to change the key to a different value.  You can also use `up --host <address>` to specify the host.

Data is stored by default in `$HOME/Code/retain-pdf/data`.  When developing in a different checkout, use the `RETAINPDF_DATA_ROOT` environment variable to avoid running OCR and translation processes for each checkout.

## IV. "Unable to Connect to Backend" Issue in WSL2

**Symptom:** The backend is running, and `curl http://127.0.0.1:41000/health` works correctly within the WSL environment. However, the Windows browser displays the error message "The frontend is unable to connect to the backend."

**Root Cause:**  The localhost forwarding feature in WSL2 may be failing on a per-port basis, resulting in an asymmetry where the "frontend port (40001) can be forwarded, but the backend port (41000) cannot."  This means that Windows cannot reach the service running in WSL at `127.0.0.1:41000`, and the browser is trying to connect directly to the backend using the address `:41000` specified in the configuration.

**Solution:**  Make the frontend and backend use the **same origin** so that the browser only accesses port 40001:

```bash
ops/development/dev.sh up --same-origin
```

This changes the static server to `serve_same_origin.py`, which, in addition to serving static files, proxies requests to the `/api` path to `127.0.0.1:41000` within WSL, bypassing the localhost forwarding.

Note that this **does not** restrict the backend to only listening on the local machine. The proxying is done on the server side, and the browser only needs to be able to reach port 40001.  The two services started by `dev.sh` still bind to `0.0.0.0` (except for the backend when using the default key, as mentioned above).  This is by design; the `ops/development/tests/test_dev_sh.py` file enforces this behavior. In other words, the problem is not the listening surface, but rather the port that the browser is trying to access.  To restrict access, you need to use a firewall or authentication.

**This is a workaround for a specific environment and is not the default behavior:**  Normally, you should use `up` without any additional arguments.  Only use `--same-origin` if you are experiencing issues with port forwarding or if you do not want the browser to connect directly to the backend (e.g., to handle CORS).

If port 40001 itself cannot be forwarded, access the backend using the WSL IP address: `http://<WSL-IP>:40001`.

### Accessing via Local Network IP, Public IP, or Domain

Starting October 22, 2026, the backend will only send CORS headers to "local pages" and "pages on the same host." When listening on a loopback address, it will also validate the `Host` header (see [API Main Entry Point 1.1](api/index.md#11-source-and-host-for-single-machine-mode) for details).  The following table shows the configuration required for different access methods:

| Access Method | Required Configuration |
|---|---|
| Local `http://127.0.0.1:40001` / `http://localhost:40001` | No configuration required |
| Local network / Public IP with two ports: page `http://<IP>:40001`, API `http://<IP>:41000` | No configuration required: the page and API are on the same host, but on different ports. The backend must listen on a non-loopback address, so the key cannot be the default value. |
| Domain with two ports: `http://box.example.com:40001` → `:41000` | No configuration required (same as above) |
| `--same-origin` (`serve_same_origin.py`) | No configuration required: the browser sees the same origin, and the backend receives a `Host` header of `127.0.0.1:41000`. |
| Page and API on different hosts (e.g., page `https://pdf.example.com`, API `http://10.0.0.2:41000`) | `RUST_API_ALLOWED_ORIGINS=https://pdf.example.com` |
| Backend only listening on `127.0.0.1`, a reverse proxy puts the domain in the `Host` header | `RUST_API_ALLOWED_HOSTS=pdf.example.com`, otherwise, all requests will receive a `403 request host is not allowed` error. |
| Docker (web container uses same-origin proxy, backend listens on `0.0.0.0`) | No configuration required; to prevent DNS rebinding, you can set `RUST_API_ALLOWED_HOSTS` (see `ops/deployment/docker/delivery/docker/app.env`). |

## V. Authentication and Credentials

- **Backend Key:**  The `xApiKey` from `frontend/web/runtime-config.local.js` is read by `dev.sh` and exported as `RUST_API_KEYS`.
- **No key is required in the browser when using same-origin mode:** `serve_same_origin.py` adds the `X-API-Key` header during proxying.  If the request already contains a key (e.g., configured in "Settings" -> "Credentials"), it will be passed through unchanged.
- **Model / OCR Credentials:**  Enter these in "Settings" -> "Credentials".

## VI. Common Issues

| Problem | Solution |
|---|---|
| "Cannot find `runtime-config.local.js`" | See step 3 above; the file is missing or `xApiKey` is empty, which prevents `up` from starting. |
| `lsof: command not found` | `down` and `status` depend on this command; install it with `apt install lsof`. |
| `required backend artifacts are missing` | Run the `dev_stack.py` script once to complete the build process (do not use `--fast`). |
| Typst rendering errors | Make sure Typst is in the `PATH` or that `TYPST_BIN` points to the executable. |
| Ports are occupied | The ports used by `dev.sh` are fixed (40001 / 41000 / 41002 / 42000); try running `down` first. |
| Frontend changes are not reflected | The `dist/` directory contains the committed build artifacts; rebuild the bundle after modifying the source code (e.g., `npm run verify`). |
| Backend is running, but the page displays an error | Check the `/health` endpoint using `dev.sh status`. If using same-origin mode, verify that `serve_same_origin.py` is running. |