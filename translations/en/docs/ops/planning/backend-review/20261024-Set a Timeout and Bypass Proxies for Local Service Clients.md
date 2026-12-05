> English translation of [docs/ops/planning/backend-review/20261024-连本机服务的客户端不走代理有超时.md](../../../../../../docs/ops/planning/backend-review/20261024-连本机服务的客户端不走代理有超时.md). The Chinese original is authoritative.

# Clients connecting to the same machine should not go through a proxy and should have timeouts

> 2026-10-24, addressing the [Server-Side Engineering Review](20261024-Backend%20Engineering%20Review.md) for M9. Branch: `fix/loopback-clients-no-proxy`.

## Problem

By default, `reqwest` uses the `HTTP_PROXY`, `ALL_PROXY` environment variables to determine which requests should go through a proxy. Any address not listed in `NO_PROXY` is sent to the proxy, including loopback addresses.
Users in China often configure proxies in their terminals or system settings, but `NO_PROXY` may not always include `127.0.0.1`.

- The `rust_api` connects to the `retain-jobsd` client (using `reqwest::Client::new()` in `retainpdf-jobs/src/runtime_gateway.rs`'s `JobsClient`).
  This connection goes through the proxy, and there are no timeouts. When `jobsd` hangs, requests to cancel, force delete, or trigger actions will remain pending, causing the processing function to hang.
- The health probes for the two sub-services (jobsd and the AI service) have timeouts, but they also go through the proxy. When a proxy is configured, the probes fail, causing the sub-services to be incorrectly marked as down and repeatedly restarted.
- The `retainpdf` command-line tool also connects to the backend server through a proxy.

The repository connects to external services, but the intended targets are the clients on the same machine (Paddle, OCR probe, model executor, `paddle_markdown`, `retainpdf-agent`).
These clients should have already had `.no_proxy()` configured, but they were missed.

## Solution

- `JobsClient`: Added `.no_proxy()`, connection timeout of 2 seconds, and request timeout of 10 seconds.  `launch` and `cancel` operations on the `jobsd` side are acknowledged and returned immediately, so a 10-second timeout is sufficient.
  The timeout for terminating the process tree is 10 seconds plus the grace period (`worker_terminate_grace_secs`, default is 3 seconds), as it needs to wait for `jobsd` to stop the workers.
  The handling of timeouts remains the same: failed requests will still be retried a few times, and if they still fail, the task will be marked as failed.  Cancellation and un-cancellation will only generate warnings.  Termination will return an error, and the calling party will decide whether to force a terminal state.
- Health probe client (`backend/api/src/runtime/probe_client.rs`): Added `.no_proxy()`.
- `retainpdf` command-line connection to the backend (`backend/cli/src/context.rs`): Added `.no_proxy()`. The backend address is obtained from `~/.retainpdf/run/backend.json`, which contains the loopback address configured on the desktop version.

## Not Implemented

- Client for the AI service from `rust_api` (`retainpdf-ai/src/gateway.rs`'s `AiGateway`): This part will be addressed later. It only has a connection timeout and also goes through the proxy. The documentation suggests that users should add `127.0.0.1,localhost` to their `NO_PROXY` variable. This will be changed together with the AI service in the future.
- These changes were not consolidated into a single public constructor function: They are located in four different packages (tasks, `rust_api`, command-line, and AI), and adding a new package dependency just for a `.no_proxy()` call is not worthwhile.

## Testing

- `retainpdf-jobs`'s `runtime_gateway::tests`: If `jobsd` receives a request and doesn't respond, the request will error out after the timeout, rather than hanging indefinitely.
  If `jobsd` responds after 900ms, the termination of the process tree will succeed within the 1-second grace period and will time out if the grace period is 0 seconds.
- `retainpdf-jobs/tests/jobsd_client_ignores_proxy.rs`: A separate test file (which requires modifying the proxy environment variables for the process, and other tests that create clients would be affected).
  This sets `HTTP_PROXY` and `ALL_PROXY` to ports that are not being listened on and removes `NO_PROXY`, ensuring that requests reach a fake `jobsd` on the local machine.
- Reverse verification: Removing `.no_proxy()` will cause the proxy to fail (red flag within 3 seconds), and removing the two timeouts will cause the termination test to fail and the `jobsd` not responding test to hang indefinitely.
- Only `.no_proxy()` was added to the health probe and command-line connections, and no tests were added for them. Modifying the proxy environment variables requires creating a separate test process, and `build_probe_client` is internal to `rust_api`, while `Backend` is internal to the command-line tool.