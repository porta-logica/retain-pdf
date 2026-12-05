> English translation of [docs/ops/planning/api-reorg/20261022-单机来源和主机校验.md](../../../../../../docs/ops/planning/api-reorg/20261022-单机来源和主机校验.md). The Chinese original is authoritative.

# Single-Machine Source and Host Validation

2026-10-22. Branch `fix/single-mode-origin-checks`. From section 6 of "Settings and Platform Interface Audit" (20261022-设置与平台接口审计.md),
the user is setting "strict" in the "[Retention]" (20261022-设置与平台接口删留.md) section.

## Problem

- In single-machine mode, the `cors_layer` is set to `CorsLayer::permissive()`, and the default key for the development stack (`dev-local-key`) is publicly available. This allows any webpage to make cross-origin requests to the local API, reading the responses (which include credentials and local OCR commands), effectively widening the scope of the vulnerability from "local programs can do it" to "any webpage can do it."
- More seriously, the assistant terminal WebSocket (`/api/v1/ai/terminal?api_key=…`) does not have CORS protection. The handling function only checks the key, and `dev.sh` is running with `RETAIN_AI_FX_SHELL_MODE=1`, allowing any webpage to connect and execute commands. The AI service's own `/v1/fx/terminal` endpoint (port 41100, localhost) also only checks the key, allowing webpages to connect directly.
- CORS protection is ineffective against DNS rebinding. After an attacker resolves a domain to `127.0.0.1`, the page and API are considered to be on the same origin, and requests with a key do not require CORS.

## Implemented Solution

### A List of Allowed Origins, Shared by CORS and Terminals

`OriginPolicyConfig::allows_origin` (located in `backend/packages/retainpdf-core/src/config/origin_policy.rs`) only accepts `http(s)://host[:port]`. Three categories are allowed:

1.  Loopback: `localhost`, `127.0.0.0/8`, and `[::1]`, regardless of port or HTTP/HTTPS.
2.  The host and the `Host` or `X-Forwarded-Host` of the request are the same, but the port is different. `X-Forwarded-Host` should be trusted because a cross-origin page must first send a preflight request. The preflight request only contains the header name, not the value, which will fail. WebSockets and simple requests cannot have custom headers.
3.  Origins listed in the `RUST_API_ALLOWED_ORIGINS` environment variable (comma-separated, converted to lowercase, and compared precisely after removing trailing `/`. Wildcards are not supported; `null` is ignored).

`null`, `file://`, iframes, and any origin containing a path or username are rejected.

-   **CORS**: `AllowOrigin::predicate` is used. If an origin is not on the allowed list, **only the CORS header is omitted, it is not rejected**: When `serve_same_origin.py` forwards the request, the `Host` becomes `127.0.0.1:41000`, and the page's `Origin` (e.g., `http://192.168.x.x:40001`) is forwarded as is. The browser sees this as the same origin, and if CORS were enabled, it would be blocked, preventing the page from loading. Therefore, CORS is disabled. Method and request header echoing (the origin is already restricted) are enabled. The response headers include `ExposeHeaders::any()` (as before, download requires reading `Content-Disposition`, `Content-Range`, and `ETag`), and no credentials are included (the single-machine frontend does not send any).
-   **Terminals**: For the `/api/v1/ai/terminal` endpoint, if the `Origin` header is present and not on the allowed list, a 403 error is returned (using a unified error message: "request origin is not allowed") before the key is checked. The logs record the origin but not the key. If the `Origin` header is not present (e.g., for command-line clients), the key is still checked.
-   **AI Service Terminals**: For the `/v1/fx/terminal` endpoint, any `Origin` header is rejected (disabled before the handshake, returning a 403 error from uvicorn). Browsers never directly connect to this endpoint. Legitimate clients are only the `rust_api` proxy (which does not send the `Origin` header) and the command-line interface. Maintaining a separate list of allowed origins on the Python side is not necessary.

### Host Validation (Protection Against DNS Rebinding)

The `auth::reject_foreign_host` function is applied to all routes on the complete API and the second port, but only in single-machine mode:

-   When the backend listens on a loopback address (`RUST_API_BIND_HOST` is `127.0.0.0/8` or `::1`, and fixed to `127.0.0.1` for desktop versions), the `Host` header must be `localhost`, a literal IP address, or a hostname listed in `RUST_API_ALLOWED_HOSTS` (compared after removing the port and converting to lowercase). Otherwise, a 403 error ("request host is not allowed") is returned. In a DNS rebinding attack, the `Host` header will always be the attacker's domain, not a literal IP address, so literal IP addresses are allowed (this does not affect local network or container IP probing).
-   When listening on a non-loopback address (e.g., Docker's `0.0.0.0` or a development stack with a changed key), the `RUST_API_ALLOWED_HOSTS` environment variable is checked only if it is set. If it is not set, no check is performed. This prevents existing domains from becoming inaccessible after upgrades.
-   Only the `Host` header (or `:authority` for HTTP/2) is checked, not the `X-Forwarded-Host` header. In a DNS rebinding attack, the page and API appear to be on the same origin, allowing the attacker to set the `Host` header.
-   Requests without a `Host` header are allowed. In a DNS rebinding attack, the browser will always include a `Host` header.
-   A 403 error is used instead of a 421 error. This aligns with the existing "unified" error message (used for multi-user cookie origin checks) and avoids a potential issue where some browsers might receive a 421 error ("This server cannot handle a request from this origin") and attempt to resend the request on a different connection.

**The `/health` endpoint is not excluded.** All known probes have been tested: the desktop shell (`backend-http.js`) and (`port-occupant.js`) send a request to `http://127.0.0.1:<port>/health`, `dev.sh` sends a request to `http://127.0.0.1:$API_PORT/health`, `dev_stack.py` sends a request to `http://127.0.0.1:<port>/ready` (changing `0.0.0.0` to `127.0.0.1`), and the Docker health check sends a request to `http://127.0.0.1:41000/ready` and the web container's `http://127.0.0.1/health` (which is forwarded by Nginx with `Host: 127.0.0.1`). Since all of these use literal IP addresses, no exemptions were needed. Even without exemptions, this reduces the number of attack surfaces that can be exploited via DNS rebinding.

### Configuration

| Variable                       | Default | Description                                                                                                                               |
| :----------------------------- | :------ | :---------------------------------------------------------------------------------------------------------------------------------------- |
| `RUST_API_ALLOWED_ORIGINS`    | (empty) | Additional origins that are allowed. Must be set if the page and API are on different hosts.                                               |
| `RUST_API_ALLOWED_HOSTS`       | (empty) | Additional hostnames that are allowed. Must be set if listening on a loopback address with a reverse proxy that includes the hostname in the `Host` header; must be set to be checked when listening on a non-loopback address. |

The variable names are consistent with the `RUST_API_BIND_HOST` family and represent configuration options for the single-machine server. The `RETAIN_ALLOWED_ORIGINS` variable in multi-user mode has a different meaning (related to credentials and cookie request handling) and is not merged or affected.

## Frontend Requirements

If the desktop gateway fails to start, it should fall back to `file://`. In testing (with Electron 44.4.3), `fetch` requests without an `Origin` header are not affected. The terminal WebSocket handshake includes an `Origin: file://` header, which is not allowed. The frontend has already implemented this in `fix/desktop-gateway-origin`: when the gateway port is exhausted, it falls back to port 0 and returns `file://`. When falling back to `file://`, the `webRequest.onBeforeSendHeaders` function is used to change the `Origin` header to `http://127.0.0.1` for requests sent to the local `apiBase`. See the [handoff document](../../core/frontend/backend-changes-handoff.md) for details.

## Not Implemented

-   The HTTP interface of the AI service (port 41100) does not have `Host` validation. It does not have CORS enabled, so cross-origin webpages cannot read the responses; however, when DNS rebinding occurs to port 41100, the page and API appear to be on the same origin, allowing a webpage to send requests with the default key to the HTTP interface (e.g., for question answering and chat). The terminal endpoint is protected by the "reject requests with an `Origin` header" rule. A separate rule is needed for the HTTP interface.
-   The multi-user mode is not modified.