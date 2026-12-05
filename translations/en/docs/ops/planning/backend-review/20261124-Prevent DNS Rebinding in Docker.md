> English translation of [docs/ops/planning/backend-review/20261124-Docker防DNS-rebinding.md](../../../../../../docs/ops/planning/backend-review/20261124-Docker防DNS-rebinding.md). The Chinese original is authoritative.

# Docker DNS Rebinding Protection

2026-11-24. This outlines the H1 for auditing (operations and security) of the API, focusing on enterprise-level features.  Branch: `fix/docker-host-check`.

## Problem

Two seemingly reasonable rules, when combined, create a vulnerability. Previous documentation ([local network exposure and placeholder keys](20261024-LAN%20Exposure%20and%20Placeholder%20Keys.md), [single-machine origin and host verification](../api-reorg/20261022-single-machine-origin-and-host-validation.md)) didn't address this interaction:

1. The NGINX web container forwards requests without the `X-API-Key` header by adding a backend key (`nginx.conf.template`, `server_name _`, `Host` is forwarded as is).
2. The backend, listening on `0.0.0.0` (`delivery/docker/app.env`), only checks the `Host` header if it's configured with `RUST_API_ALLOWED_HOSTS` (`retainpdf-core/src/config/origin_policy.rs`'s `allows_host`).

By default, the host's ports are only open on `127.0.0.1:40001`, blocking external machines but not the local browser. A user opens a malicious webpage, which resolves its domain to `127.0.0.1`. The browser can then access `http://<that_domain>:40001/api/*` with the same origin, NGINX adds the key, and the backend doesn't check the `Host` – potentially allowing deletion of books, restoring backups, or changing credentials.

## Solution

- **Host-based filtering in NGINX:**  The backend cannot easily detect if a request passed through NGINX or if it's exposed externally. Rejecting requests at the backend would break the default deployment. Therefore, filtering will be done at the NGINX layer:
  - `map $host $retainpdf_host_allowed`:  `localhost`, `*.localhost`, IPv4 literals, IPv6 literals (must include the colon – domains consisting only of `0-9a-f` and periods like `abc.cafe` are not considered literals), and hostnames from `RETAINPDF_ALLOWED_HOSTS` are considered "local".
  - Only requests originating from the local host, and without an `X-API-Key` header, will have the backend key added. Requests with a pre-existing `X-API-Key` are forwarded as usual (preventing the attacker from obtaining the key).
  - For other hosts, requests without a key, and requests that *would* normally have the backend key added, the `/api/` endpoint and streaming endpoints will return a 403 error. The error response includes `error.details.reason` set to `host_not_allowed`, and a `message` instructing the user to configure the `RETAINPDF_ALLOWED_HOSTS` variable in `web.env`.
  - Multi-user configurations are not affected by this (the key is not added if `RETAINPDF_PROXY_API_KEY` is empty), and the behavior remains unchanged.
- **`RETAINPDF_ALLOWED_HOSTS`:** This variable (in `web.env`, comma or space-separated, and can include ports) will be handled by a new entrypoint script, `allowed-hosts.sh` (located at `/docker-entrypoint.d/16-retainpdf-allowed-hosts.sh` in the image, and executed before template expansion).  This script will generate an `allowed-hosts.map` file. It only accepts characters `[a-z0-9.-]`, skips any line containing other characters and issues a warning, and uses `set -f` to prevent wildcard expansion.
- **Upgrade Impact:** Deployments that use domain names (host NGINX example, local machine names) will require the hostname to be specified in `web.env` after the upgrade, or the `/api/` endpoint will return a 403 error. This will be documented in the delivery package README, the host NGINX example, and `docs/core/api/index.md`.

## Testing

- `.github/scripts/tests/test_docker_nginx_host_check.py`: This script statically checks that each location that adds a key is protected, and that the script is included in the image. It then executes the entrypoint script (checking case sensitivity, ports, illegal characters, and `*`).  It uses a *real* NGINX instance to render the templates, and sends requests with different `Host` headers to a mock backend:
  -  `localhost`, `IP addresses`, `[::1]`, `*.localhost`, and domains listed in `RETAINPDF_ALLOWED_HOSTS` should have the key added.
  - `evil.example`, `abc.cafe`, and `dead.beef` should return a 403 error (including for streaming endpoints).
  - Requests with a pre-existing key should be forwarded as usual.
  - Multi-user configurations (where the key is not added) should not be blocked.
  - The CI environment uses Ubuntu with a built-in Nginx. The test will fail if Nginx is not found.  The test is skipped if Nginx is not installed on the local machine.
- The tests are not run inside a real container; instead, the image is built within the CI web image pipeline.