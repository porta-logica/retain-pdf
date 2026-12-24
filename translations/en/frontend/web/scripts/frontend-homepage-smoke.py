#!/usr/bin/env python3

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

try:
    import websocket
except ImportError as exc:
    raise SystemExit("python websocket-client is required for this smoke script") from exc


DEFAULT_URL = "http://127.0.0.1:40001/?v=homepage-smoke"

# The two methods that truly load bookshelf data during the initial startup of the homepage are: list The endpoint.
#
# The bookshelf is document-first：First fetchDocumentList Grab the document，Again fetchJobsByIds
#（GET /api/v1/jobs?job_ids=…）Add a live status overlay to documents with tasks. Book shelf list /api/v1/library/books
# Backend has been deleted（2026-10-22）. With `?` The purpose is to only recognize list Request，Take /api/v1/documents/<id>/thumbnail
# These supplemental requests, on a per-card basis, are not applicable（A single cold start can involve hundreds，If they are wrong, it's like making a baseless assertion）。
LIBRARY_LIST_URL_MARKERS = ("/api/v1/documents?", "/api/v1/jobs?")


def is_library_list_url(url):
    return any(marker in url for marker in LIBRARY_LIST_URL_MARKERS)


def parse_args():
    parser = argparse.ArgumentParser(description="Smoke test the RetainPDF homepage in Chromium.")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--chromium", default="")
    parser.add_argument("--debug-port", type=int, default=9231)
    parser.add_argument("--wait-seconds", type=float, default=8)
    parser.add_argument("--min-books", type=int, default=1)
    parser.add_argument("--json", action="store_true")
    return parser.parse_args()


def chromium_binary(explicit):
    if explicit:
        return explicit
    for candidate in (
        "/snap/bin/chromium",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ):
        if shutil.which(candidate) or shutil.which(candidate.split("/")[-1]) or candidate.startswith("/Applications/"):
            return candidate
    found = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if found:
        return found
    raise SystemExit("Chromium/Chrome binary not found")


def wait_for_page(debug_port):
    endpoint = f"http://127.0.0.1:{debug_port}/json/list"
    for _ in range(80):
        try:
            with urllib.request.urlopen(endpoint, timeout=1) as response:
                targets = json.load(response)
            for target in targets:
                if target.get("type") == "page" and target.get("webSocketDebuggerUrl"):
                    return target
        except Exception:
            pass
        time.sleep(0.1)
    raise RuntimeError("Chromium DevTools page target unavailable")


def make_cdp(ws):
    counter = {"id": 0}
    events = []
    responses = []

    def pump(message):
        event_method = message.get("method")
        if event_method == "Runtime.exceptionThrown":
            details = message.get("params", {}).get("exceptionDetails", {})
            events.append([
                "exception",
                details.get("text"),
                details.get("exception", {}).get("description"),
            ])
        elif event_method == "Runtime.consoleAPICalled":
            args = message.get("params", {}).get("args", [])
            events.append([
                "console",
                message.get("params", {}).get("type"),
                " ".join(str(item.get("value") or item.get("description") or "") for item in args),
            ])
        elif event_method == "Network.responseReceived":
            response = message.get("params", {}).get("response", {})
            url = response.get("url", "")
            if is_library_list_url(url) or "app.bundle" in url or "runtime-config" in url:
                responses.append([response.get("status"), url])

    def send(method, params=None):
        counter["id"] += 1
        message_id = counter["id"]
        ws.send(json.dumps({"id": message_id, "method": method, "params": params or {}}))
        while True:
            message = json.loads(ws.recv())
            pump(message)
            if message.get("id") == message_id:
                return message

    def drain(seconds):
        # Proactively promote during the waiting period socket，Instead of doing that sleep。CDP The incident occurred in sleep During this period, only the kernel will be affected
        # In the receive buffer，Wait for the next time send() Also accept recycling——On the homepage, you need to display hundreds of thumbnail images during the initial cold start
        # Request，Relying on the buffer to hold the bottom-most value could potentially lead to incorrectly asserting the actual value that needs to be asserted list Respond to the pressure.
        deadline = time.monotonic() + seconds
        original_timeout = ws.gettimeout()
        try:
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return
                ws.settimeout(min(0.25, remaining))
                try:
                    pump(json.loads(ws.recv()))
                except Exception:
                    pass
        finally:
            ws.settimeout(original_timeout)

    return send, drain, events, responses


def evaluate_homepage(send):
    expression = """
(() => ({
  href: location.href,
  bodyText: document.body.innerText.slice(0, 1200),
  runtimeConfig: window.__FRONT_RUNTIME_CONFIG__ || {},
  appShell: !!document.getElementById('app-shell'),
  addPdf: !!document.getElementById('library-add-pdf-btn'),
  listChildren: document.getElementById('recent-jobs-list')?.children.length ?? -1,
  emptyClass: document.getElementById('recent-jobs-empty')?.className || '',
}))()
"""
    result = send("Runtime.evaluate", {
        "expression": expression,
        "returnByValue": True,
        "awaitPromise": True,
    })
    return result.get("result", {}).get("result", {}).get("value") or {}


def click_add_pdf(send):
    # Cannot be synchronized after completion DOM。#library-add-pdf-btn It's ordinary React <button>，element.click()
    # Completely controllable（onClick → requestOpenUpload Synchronous distribution CustomEvent）；But it opens...
    # translation-workflow-dialog Yes Radix Dialog of Content，**It doesn't mount at all when closing**，
    # Please wait React Next beat commit First appeared portal Inside. The older version would highlight the expression immediately after clicking on it
    # getElementById，Therefore, I always read... null → className/open Double vacancy → It is guaranteed to hang.
    # Sibling script frontend-homepage-actions-smoke.py I've already stepped in that same hole（See it click Commentary）。
    #
    # Use polling instead of a fixed interval delay：If the mounting is quick, return early，There's also a downside 5 Maximum time limit reached.
    expression = """
(async () => {
  const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const button = document.getElementById('library-add-pdf-btn');
  button?.click();
  const deadline = Date.now() + 5000;
  let dialog = null;
  while (Date.now() < deadline) {
    dialog = document.getElementById('translation-workflow-dialog');
    if (dialog?.dataset?.open === '1') break;
    await delay(100);
  }
  return {
    clicked: !!button,
    className: dialog?.className || '',
    open: dialog?.dataset?.open || '',
    ariaExpanded: button?.getAttribute('aria-expanded') || '',
    buttonWorkflowOpen: button?.dataset?.workflowOpen || '',
  };
})()
"""
    result = send("Runtime.evaluate", {
        "expression": expression,
        "returnByValue": True,
        "awaitPromise": True,
    })
    return result.get("result", {}).get("result", {}).get("value") or {}


def evaluate_inline_error(send):
    """The state of the in-line error box. This must be displayed when the dialog box is opened**Subsequently**Just picked.

    #error-box-inline By InlineErrorBox Rendering，However, it was hung WorkflowPanel The input field, also known as the dialog box
    Internally. Previously, this and the others summary Let's click together**Previously**Collection，At that time, the dialog box was not yet loaded，So
    textContent/className `""` (empty string)，The assertion "Is the 'internal error' visible?" has never been truly
    Completed——This is dead code. I'm deleting it here，Make it effective again.

    present Only record the continuous repetition：The dialog box is rendered in steps，The "error box" may not always appear in every form，Use it as
    Hard constraints can introduce a vulnerability that is unrelated to the intended purpose of this assertion.
    """
    expression = """
(() => {
  const box = document.getElementById('error-box-inline');
  return {
    inlineErrorPresent: !!box,
    inlineErrorText: box?.textContent || '',
    inlineErrorClass: box?.className || '',
  };
})()
"""
    result = send("Runtime.evaluate", {
        "expression": expression,
        "returnByValue": True,
        "awaitPromise": True,
    })
    return result.get("result", {}).get("result", {}).get("value") or {}


def probe_api_base(api_base, timeout=4):
    """apiBase Can you connect? Reason for failure to reach，If reachable, return an empty string.

    This smoke From 127.0.0.1:40001 Load page，But on the page, there is apiBase By
    runtime-config.local.js Decision，When using this device, it is configured to connect to a local network IP（Backend binding 0.0.0.0）。
    Try a different network environment IP I don't understand，However, failure will manifest as "no bookshelf detected." list The "response" format is emerging
    ——That statement completely fails to pinpoint the real reason. Let's investigate this further，Clearly state your point.

    Any HTTP All responses are considered achievable，Including 401/404：The thing to verify is connectivity，There is no endpoint.
    """
    url = f"{str(api_base or '').rstrip('/')}/"
    try:
        urllib.request.urlopen(url, timeout=timeout)
    except urllib.error.HTTPError:
        return ""
    except Exception as exc:  # URLError / timeout / DNS Waiting
        return f"{type(exc).__name__}: {exc}"
    return ""


def assert_homepage(summary, click, events, responses, min_books):
    errors = []
    runtime = summary.get("runtimeConfig") or {}
    if not summary.get("appShell"):
        errors.append("app shell is missing")
    if not summary.get("addPdf"):
        errors.append("add PDF button is missing")
    if not runtime.get("apiBase"):
        errors.append("runtimeConfig.apiBase is empty")
    if not runtime.get("xApiKey"):
        errors.append("runtimeConfig.xApiKey is empty")
    if int(summary.get("listChildren") or 0) < min_books:
        errors.append(f"recent jobs list has fewer than {min_books} item(s)")
    # These two keys are由 evaluate_inline_error Enter text after the dialog box is opened（See the function's comments）。
    inline_error = str(summary.get("inlineErrorText") or "").strip()
    inline_error_class = str(summary.get("inlineErrorClass") or "")
    if inline_error and inline_error != "-" and "hidden" not in inline_error_class:
        errors.append(f"inline error is visible: {inline_error}")
    if click.get("open") != "1":
        errors.append("add PDF did not open translation workflow dialog")
    exceptions = [event for event in events if event and event[0] == "exception"]
    if exceptions:
        errors.append(f"runtime exceptions: {exceptions[:3]}")
    library_responses = [item for item in responses if is_library_list_url(item[1])]
    if not library_responses:
        errors.append(
            "no library list response observed "
            f"(expected one of {', '.join(LIBRARY_LIST_URL_MARKERS)})"
        )
    elif not any(int(item[0]) == 200 for item in library_responses):
        errors.append(f"library list did not return 200: {library_responses[:3]}")
    if errors:
        raise AssertionError("; ".join(errors))


def main():
    args = parse_args()
    binary = chromium_binary(args.chromium)
    profile = tempfile.mkdtemp(prefix="retainpdf-homepage-smoke-")
    proc = subprocess.Popen([
        binary,
        "--headless=new",
        "--no-sandbox",
        "--disable-gpu",
        "--disable-extensions",
        f"--remote-debugging-port={args.debug_port}",
        "--remote-allow-origins=*",
        f"--user-data-dir={profile}",
        "about:blank",
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        target = wait_for_page(args.debug_port)
        # The timeout value must be greater than the maximum polling limit within the page（click_add_pdf Maximum waiting time 5 Instant mounting），Otherwise
        # awaitPromise of Runtime.evaluate First, we will socket Wait for timeout.
        ws = websocket.create_connection(target["webSocketDebuggerUrl"], timeout=30)
        send, drain, events, responses = make_cdp(ws)
        send("Runtime.enable")
        send("Page.enable")
        send("Network.enable")
        send("Page.navigate", {"url": args.url})
        drain(args.wait_seconds)
        summary = evaluate_homepage(send)
        # apiBase If you don't understand，Each subsequent data class assertion fails for an unspecified reason.
        unreachable = probe_api_base((summary.get("runtimeConfig") or {}).get("apiBase"))
        click = click_add_pdf(send)
        summary.update(evaluate_inline_error(send))
        report = {
            "summary": summary,
            "click": click,
            "events": events,
            "responses": responses,
        }
        if unreachable:
            api_base = (summary.get("runtimeConfig") or {}).get("apiBase")
            raise AssertionError(
                f"apiBase Unattainable ({api_base}) —— {unreachable}；"
                "The page starts from 127.0.0.1 Load，But API The route is runtime-config in apiBase"
            )
        assert_homepage(summary, click, events, responses, args.min_books)
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(f"homepage smoke ok: {summary.get('listChildren')} books, url={summary.get('href')}")
        return 0
    except Exception as exc:
        if "report" in locals():
            print(json.dumps(report, ensure_ascii=False, indent=2), file=sys.stderr)
        print(f"homepage smoke failed: {exc}", file=sys.stderr)
        return 1
    finally:
        try:
            proc.terminate()
        except Exception:
            pass
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
