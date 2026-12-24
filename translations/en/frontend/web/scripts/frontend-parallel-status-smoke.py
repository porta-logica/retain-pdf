#!/usr/bin/env python3

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

try:
    import websocket
except ImportError as exc:
    raise SystemExit("python websocket-client is required for this smoke script") from exc


# 40002 Yes frontend/web-react That Vite Port for migrating the workspace（See README），This script asserts that:
# Yes frontend/web of DOM，By default, the development port must point to the current workspace 40001
# （With scripts/frontend-homepage-smoke.py Consistent）。
DEFAULT_URL = "http://127.0.0.1:40001/?mock=parallel"


def parse_args():
    parser = argparse.ArgumentParser(description="Smoke test RetainPDF parallel translation/render status in Chromium.")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--chromium", default="")
    parser.add_argument("--debug-port", type=int, default=9234)
    parser.add_argument("--wait-seconds", type=float, default=6)
    parser.add_argument("--json", action="store_true")
    return parser.parse_args()


def chromium_binary(explicit):
    if explicit:
        return explicit
    for candidate in (
        "/snap/bin/chromium",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/usr/bin/google-chrome",
        "/usr/bin/google-chrome-stable",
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

    def send(method, params=None):
        counter["id"] += 1
        message_id = counter["id"]
        ws.send(json.dumps({"id": message_id, "method": method, "params": params or {}}))
        while True:
            message = json.loads(ws.recv())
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
            if message.get("id") == message_id:
                return message

    return send, events


def evaluate(send, expression):
    result = send("Runtime.evaluate", {
        "expression": expression,
        "returnByValue": True,
        "awaitPromise": True,
    })
    return result.get("result", {}).get("result", {}).get("value") or {}


def append_mock_query(url):
    parsed = urllib.parse.urlparse(url)
    query = urllib.parse.parse_qs(parsed.query)
    if query.get("mock") == ["parallel"]:
        return url
    separator = "&" if parsed.query else "?"
    return f"{url}{separator}mock=parallel"


def collect_report(send):
    # Landing site information（Homepage page-level status cards #job-status-card Rewritten after being taken offline）：
    # The purpose of this script is to "mark the most recent task card." → I can see the progress of the task/Progress，And not controlled by the backend render
    # "Preheat to secure the main stage." The progress indicator has been consolidated within the "Progress" section of the book details pop-upTab：
    #   Bookcase card（.recent-job-item[data-book-card]）→ #book-detail-dialog
    #   → Tap #book-detail-tab-processing → #book-detail-panel-processing
    #   → #book-detail-status-section → Embedded status card #book-detail-job-status-card
    # Kaine id It is the original contract name plus book-detail- Prefix（createPrefixedStatusCardIds）。
    # Book details Tab Yes Radix Tabs，Activate the hanging state mousedown Up，Therefore, simulate a click to complete
    # mousedown→click。
    return evaluate(send, """
(async () => {
  const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const fire = (el, type) => el?.dispatchEvent?.(new MouseEvent(type, { bubbles: true, cancelable: true, button: 0 }));
  const click = (el) => { fire(el, "mousedown"); fire(el, "click"); };
  const flat = (el) => (el?.innerText || el?.textContent || "").replace(/\\s+/g, " ").trim();
  const cardSelector = "[data-book-card], recent-job-card, .recent-job-item";

  const firstCard = document.querySelector(cardSelector);
  click(firstCard);
  await delay(1200);
  click(document.getElementById("book-detail-tab-processing"));
  await delay(1800);

  const panel = document.getElementById("book-detail-panel-processing");
  const statusCard = document.getElementById("book-detail-job-status-card");
  const selectedStep = statusCard?.querySelector?.(".status-stage-step[aria-selected='true'], .status-stage-step.is-selected");
  const activeStep = statusCard?.querySelector?.(".status-stage-step.is-active");
  return {
    href: location.href,
    cardCount: document.querySelectorAll(cardSelector).length,
    firstJobId: firstCard?.jobId || firstCard?.dataset?.jobId || "",
    firstCardText: flat(firstCard),
    firstCardStatus: firstCard?.dataset?.status || "",
    firstCardBadges: Array.from(firstCard?.querySelectorAll?.("[data-badge-label]") || []).map((el) => el.dataset.badgeLabel),
    firstCardProgressWidths: Array.from(firstCard?.querySelectorAll?.("[style*='width']") || []).map((el) => el.style?.width || "").filter(Boolean),
    detailOpen: document.getElementById("book-detail-dialog") ? "1" : "",
    processingPanelOpen: panel && !panel.hasAttribute("hidden") ? "1" : "",
    statusSectionPresent: document.getElementById("book-detail-status-section") ? "1" : "",
    statusCardPresent: statusCard ? "1" : "",
    statusHidden: Boolean(statusCard?.classList?.contains("hidden")),
    statusText: flat(statusCard),
    ringLabel: document.getElementById("book-detail-status-ring-label")?.textContent || "",
    ringValue: document.getElementById("book-detail-status-ring-value")?.textContent || "",
    stageDetail: document.getElementById("book-detail-status-stage-detail")?.textContent || "",
    progressPercent: document.getElementById("book-detail-status-progress-percent")?.textContent || "",
    progressText: document.getElementById("book-detail-job-progress-text")?.textContent || "",
    selectedStageKey: selectedStep?.dataset?.stageKey || statusCard?.dataset?.selectedStage || "",
    activeStageKey: activeStep?.dataset?.stageKey || "",
  };
})()
""")


def percent_values(raw_widths):
    """Take ["13%"] Parse this inline width into a numerical value，Unparsable discard."""
    values = []
    for raw in raw_widths:
        try:
            values.append(float(str(raw).replace("%", "").strip()))
        except ValueError:
            continue
    return values


def assert_parallel_status(report, events):
    errors = []
    card_text = report.get("firstCardText", "")
    status_text = report.get("statusText", "")
    combined = " ".join([
        card_text,
        status_text,
        report.get("ringLabel", ""),
        report.get("ringValue", ""),
        report.get("stageDetail", ""),
        report.get("progressText", ""),
    ])
    # "Old Testament readings" #translation-workflow-dialog of data-open And #status-section
    # of hidden；The workflow pop-up is no longer an entry point for progress（"The progress bar is always located in this panel，Absolutely do not open
    # #translation-workflow-dialog"），The page-level status cards on the homepage have also been removed. The same issue currently
    # Landing point：The card must be able to open the book details → Progress Tab Expand → Status Area/The card is actually visible and can be removed.
    if report.get("detailOpen") != "1":
        errors.append("book detail dialog did not open from the recent job card")
    if report.get("processingPanelOpen") != "1":
        errors.append("book detail processing tab did not open")
    if report.get("statusSectionPresent") != "1" or report.get("statusCardPresent") != "1":
        errors.append("processing tab did not mount the job status card")
    if report.get("statusHidden"):
        errors.append("job status card mounted hidden")
    # The text on the "Translation" side of the old "断言" (Duan Yan) card: / "Rendering in progress." The stage corner indicators are no longer being written on the book cart cards during the rendering process
    # （library-card-badge.ts Decision table for the header file："In progress"（Queueing/OCR/Translation/Rendering）Not in the index
    # Write copywriting（Easy to cut），"The loading animation should be displayed in the center of the cover."），So, those two strings are in DOM Indeed, it is
    # It no longer exists. The same task is now performed by the actual image on the card：The progress bar at the bottom of the ongoing card
    # Width = recentJobProgressPercent(item)。parallel The translation of the main lane in the scene is: 120/900≈13%、
    # Backend render Preheating is 2/3≈67%——The two values are vastly different，"Does the card correspond to the main lane or is it managed by the backend?"
    # "Preheating" and "covering" are still distinguishable，The evidence is more closely aligned with real-life scenarios than the written text.
    card_widths = percent_values(report.get("firstCardProgressWidths") or [])
    card_badges = [str(label) for label in (report.get("firstCardBadges") or [])]
    if report.get("firstCardStatus", "") not in ("queued", "running", "pending", "processing", "validating"):
        errors.append(f"recent job card is not showing the job as running: status={report.get('firstCardStatus')!r}")
    if not any(12.0 <= width <= 14.5 for width in card_widths):
        errors.append(
            "recent job card progress bar is not tracking the main translation lane "
            f"(120/900 = 13%), got {report.get('firstCardProgressWidths')}"
        )
    if any(60.0 <= width <= 75.0 for width in card_widths):
        errors.append(
            "recent job card was overwritten by background render stage "
            f"(render prewarm 2/3 = 67%), got {report.get('firstCardProgressWidths')}"
        )
    if any("Rendering" in label for label in card_badges):
        errors.append(f"recent job card badge was overwritten by background render stage: {card_badges}")
    if "Translation" not in combined:
        errors.append("status card is not showing translation content")
    if "No. 1 120/900 Batch" not in combined and "120/900" not in combined:
        errors.append("status card did not preserve translation batch progress")
    if report.get("selectedStageKey") == "render":
        errors.append("status card selected render stage for background prewarm")
    if report.get("activeStageKey") == "render":
        errors.append("status card flow highlighted render stage for background prewarm")
    exceptions = [event for event in events if event and event[0] == "exception"]
    if exceptions:
        errors.append(f"runtime exceptions: {exceptions[:3]}")
    if errors:
        raise AssertionError("; ".join(errors))


def main():
    args = parse_args()
    binary = chromium_binary(args.chromium)
    profile = tempfile.mkdtemp(prefix="retainpdf-parallel-status-")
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
        ws = websocket.create_connection(target["webSocketDebuggerUrl"], timeout=5)
        send, events = make_cdp(ws)
        send("Runtime.enable")
        send("Page.enable")
        send("Network.enable")
        send("Page.navigate", {"url": append_mock_query(args.url)})
        time.sleep(args.wait_seconds)
        report = collect_report(send)
        assert_parallel_status(report, events)
        if args.json:
            print(json.dumps({"report": report, "events": events}, ensure_ascii=False, indent=2))
        else:
            print(f"parallel status smoke ok: first={report.get('firstJobId')}, progress={report.get('progressText')}")
        return 0
    except Exception as exc:
        if "report" in locals():
            print(json.dumps({"report": report, "events": events}, ensure_ascii=False, indent=2), file=sys.stderr)
        print(f"parallel status smoke failed: {exc}", file=sys.stderr)
        return 1
    finally:
        try:
            proc.terminate()
        except Exception:
            pass
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
