> English translation of [docs/ops/planning/backend-review/20261024-key比较和请求日志.md](../../../../../../docs/ops/planning/backend-review/20261024-key比较和请求日志.md). The Chinese original is authoritative.

# Key Comparison and Request Logging

> 2026-10-24, Addressing part of the [Backend Engineering Review](20261024-Backend%20Engineering%20Review.md). Branch: `fix/auth-key-baseline` (following `fix/sync-path-confinement`).

## What was done

- **Key Comparison:** The `rust_api` ( `backend/api/src/auth.rs`), `retain-jobsd` ( `backend/jobs/src/main.rs`), and assistant terminal handshake (`backend/api/src/routes/ai_terminal.rs`) previously used `HashSet::contains`, stopping the comparison at the first different byte.
  Now, they all use `retainpdf-core`'s `api_key_matches`: each key is compared byte by byte, and keys of different lengths are considered unequal (key length is not a secret).
- **jobsd without a key:** Previously, if `api_keys` was empty, all requests were allowed. The configuration loading ensures that it is not empty, so this path is not reached, but the original implementation was "allow requests on error";
  Now, like `rust_api` and the terminal, no requests are allowed with an empty set of keys.
- **Request Logging:** `TraceLayer::new_for_http()` by default recorded the entire URI. The assistant terminal handshake allowed the key to be placed in the `?api_key=` parameter.
  When `RUST_LOG=debug` is enabled, the key was written to the logs. Now, the span only records the method, path, and HTTP version (from `app/router.rs`'s `trace_layer`).
  The default log level is `info`, so these request logs are not normally output.

## What was not done

- **Rate limiting based on failed attempts:** After H1, non-loopback listeners require keys to be at least 16 characters long. Docker generates a 64-bit hexadecimal key on initial startup, making it unrealistic to guess sequentially over the network.
  By default, the system only listens on the loopback interface. Implementing rate limiting based on the source IP address would require handling the actual address behind reverse proxies, with a cost-benefit ratio that is not favorable, so it is not implemented at this time.
- **Changing the terminal to use a key to exchange for a one-time token:** This is related to the AI component (assistant terminal) and will be addressed later.
- The key comparison on the Python side of the AI service was not modified.

## Testing

- `retainpdf-core`'s `config::auth::tests::api_key_matches_only_exact_configured_keys`: Both keys are recognized. Empty strings, one less character, one more character, and different case are not recognized. No requests are allowed with an empty set.
- `retainpdf-api`'s `api_tests::request_log`: With DEBUG logging enabled, a request to `/health?api_key=query-secret-…` results in the log showing `/health` but not the key.
  Verification: Switching back to the default span results in the log showing `uri=/health?api_key=query-secret-…`, which is a test failure.