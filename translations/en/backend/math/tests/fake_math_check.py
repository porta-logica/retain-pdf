"""Fake formula verification service：The agreement and the engine bin/rpr-math-check.js The same.tex Inside BAD Regarding the error；There are CRASH Simply exit；
There are HANG I will not respond. Startup parameters --dead Shi Lian ready If no response is received, the process will terminate. Each request will be logged to a separate line sys.argv[1] Specified file，Using the cache for testing."""

import json
import sys
import time

log_path = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else ""
if "--dead" in sys.argv:
    sys.exit(3)
print(json.dumps({"ready": True, "engine": "fake"}), flush=True)
for line in sys.stdin:
    request = json.loads(line)
    if log_path:
        with open(log_path, "a", encoding="utf-8") as log:
            log.write(request["tex"] + "\n")
    tex = request["tex"]
    if "CRASH" in tex:
        sys.exit(1)
    if "HANG" in tex:
        time.sleep(30)
    reply = {"id": request["id"], "ok": "BAD" not in tex}
    if not reply["ok"]:
        reply["error"] = "fake error"
    print(json.dumps(reply), flush=True)
