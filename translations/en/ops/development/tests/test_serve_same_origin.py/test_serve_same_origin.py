"""`serve_same_origin.py` The act of forwarding.

It combines the front-end and `/api` Located on the same port（`dev.sh up --same-origin`），Therefore, it is on the forwarding path
Any buffering will directly become visible lag for the user，Or, simply "no response." There are two long-lived connections in the backend
Generate and push simultaneously SSE：

- Real-time translation event stream `backend/api/src/routes/jobs/query/live_translation.rs`
- Streamlined answers from the reading assistant `backend/api/src/services/ai/api.rs`

There is no upstream `Content-Length` If, at that time, you had `read()` Once finished, please send it，These two spaces will remain empty，Until the agent
3600 Time out；The reading assistant no longer displays text word by word. Below is an example of the "Say one thing, pause, then say another thing" technique
Attach this nail：**Is it possible to reach the client before the upstream process finishes?**，It represents the turning point between buffering and streaming implementations.

Place it `ops/development/tests` Not instead `frontend/web/tests`：The latter `node:test`，CI of
frontend job There was no matching pair Python；This script is `dev.sh` Local stack services that are deployed and running，Follow dev.sh
Combining our own access cards，Return CI of ops tooling job Run.
"""

from __future__ import annotations

import http.client
import http.server
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "frontend" / "web" / "scripts" / "serve_same_origin.py"

FIRST_EVENT = b"data: first\n\n"
SECOND_EVENT = b"data: second\n\n"
PLAIN_BODY = b'{"ok":true}'


def _start_upstream(released: threading.Event) -> tuple[http.server.ThreadingHTTPServer, int]:
    """Upstream：`/stream` Yes SSE Shape（None Content-Length，Separate it yourself chunk）。"""

    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self) -> None:
            if self.path.endswith("/not-modified"):
                # When sending files from the backend, it includes ETag，If the browser re-verifies, it will end up here.
                self.send_response(304)
                self.send_header("ETag", '"v1"')
                self.end_headers()
                return
            if self.path.endswith("/plain"):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(PLAIN_BODY)))
                self.end_headers()
                self.wfile.write(PLAIN_BODY)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            self._send_chunk(FIRST_EVENT)
            # Stop：The client only received the first part，Second paragraph released.
            released.wait(timeout=30)
            self._send_chunk(SECOND_EVENT)
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()

        def _send_chunk(self, data: bytes) -> None:
            self.wfile.write(b"%x\r\n" % len(data) + data + b"\r\n")
            self.wfile.flush()

        def log_message(self, *args) -> None:
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, server.server_address[1]


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_until_listening(port: int, proc: subprocess.Popen, timeout: float = 20.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            output = proc.stdout.read().decode("utf-8", "replace") if proc.stdout else ""
            raise AssertionError(f"I cancelled my order because the agent didn't respond：\n{output}")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return
        except OSError:
            time.sleep(0.05)
    raise AssertionError("The agent did not start listening before the timeout")


@pytest.fixture
def proxy(tmp_path: Path):
    released = threading.Event()
    upstream, upstream_port = _start_upstream(released)
    port = _free_port()
    proc = subprocess.Popen(
        [
            sys.executable,
            str(SCRIPT),
            "--port",
            str(port),
            "--root",
            str(tmp_path),
            "--api-base",
            f"http://127.0.0.1:{upstream_port}",
            "--api-key",
            "test-key",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    try:
        _wait_until_listening(port, proc)
        yield port, released
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        upstream.shutdown()
        upstream.server_close()


def test_a_chunk_reaches_the_client_before_the_upstream_finishes(proxy) -> None:
    """The upstream only sent the first segment before stopping，The agent must have already submitted the first part.

    The buffering mechanism here resulted in a timeout：It needs to wait for the upstream to complete the entire response before it can start forwarding，
    And SSE There is no end to it.
    """
    port, released = proxy
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        conn.request("GET", "/api/v1/stream")
        # getresponse Also, include：The entire buffer implementation does not even send the initial response header first，
        # The problem lies in this sentence, not the one that follows read。
        try:
            response = conn.getresponse()
            status = response.status
            first = response.read(len(FIRST_EVENT))
        except TimeoutError:
            pytest.fail(
                "The agent saved the responses：The upstream work is not yet finished，The client didn't receive the first part "
                "（SSE It will remain empty，Until the agent times out）"
            )
        assert status == 200
        assert first == FIRST_EVENT

        # Second paragraph: Allow，Confirm that the entire stream is still intact and complete chunked End.
        released.set()
        assert response.read() == SECOND_EVENT
    finally:
        released.set()
        conn.close()


def test_a_content_length_response_is_forwarded_intact(proxy) -> None:
    """Standard response（With Content-Length）Repost exactly as is，The length header must also be preserved."""
    port, _ = proxy
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        conn.request("GET", "/api/v1/plain")
        response = conn.getresponse()
        assert response.status == 200
        assert response.getheader("Content-Length") == str(len(PLAIN_BODY))
        assert response.read() == PLAIN_BODY
    finally:
        conn.close()


def test_runtime_config_is_not_cacheable_and_stamped_once(proxy) -> None:
    """runtime-config Still need to `no-store`，And only one can be selected Cache-Control。

    Previously, there were two sources here（This script automatically posts a message，serve_static Also, treat it as a special case），Fold in half.
    """
    port, _ = proxy
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        conn.request("GET", "/runtime-config.local.js")
        response = conn.getresponse()
        assert response.status == 200
        assert response.headers.get_all("Cache-Control") == ["no-store"]
        assert b"window.location.origin" in response.read()
    finally:
        conn.close()


def test_a_304_does_not_poison_the_next_response_on_the_same_connection(proxy) -> None:
    """304 No response body，An agent cannot write it for them chunked The conclusion.

    The browser won't read those extra bytes，They will remain keep-alive Connect，Considered the next
    Response header —— The second request then resulted in a bad response.
    """
    port, _ = proxy
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        conn.request("GET", "/api/v1/not-modified", headers={"If-None-Match": '"v1"'})
        first = conn.getresponse()
        assert first.status == 304
        assert first.getheader("Transfer-Encoding") is None, "304 Things not to bring Transfer-Encoding"
        assert first.read() == b""

        # The next response on the same connection must still be parsable.
        conn.request("GET", "/api/v1/plain")
        second = conn.getresponse()
        assert second.status == 200, "304 The next response was corrupted"
        assert second.read() == PLAIN_BODY
    finally:
        conn.close()


def test_api_responses_do_not_pick_up_the_static_cache_header(proxy) -> None:
    """Reposted API The response cannot be framed with a static layer `public, max-age=3600`。

    No upstream access is allowed Cache-Control Time，An agent also can't fix it —— Task List / Details are cached by the browser
    1 hour，The result is that the progress remains stagnant, and new tasks do not appear.Server / Date Only one copy of the original is kept.
    """
    port, _ = proxy
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        conn.request("GET", "/api/v1/plain")
        response = conn.getresponse()
        assert response.status == 200
        assert response.getheader("Cache-Control") is None, "Agent for API Added caching headers in the response"
        assert len(response.headers.get_all("Server") or []) == 1, "Server There were two heads"
        assert len(response.headers.get_all("Date") or []) == 1, "Date There were two heads"
        assert response.read() == PLAIN_BODY
    finally:
        conn.close()
