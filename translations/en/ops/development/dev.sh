#!/usr/bin/env bash
#
# English translation of [ops/development/dev.sh](../../ops/development/dev.sh). The Chinese original is authoritative.
#
# Script for starting and stopping the local development stack.
#
# Why is it needed? `dev_stack.py` only starts the backend (Rust API + jobsd), while the static server needs to be started separately.
# It's a single command, but requires several environment variables (the API key needs to be extracted from `runtime-config.local.js`).
# Typing it out every time is tedious, and a single typo can prevent it from connecting.
#
# More importantly, **nohup** is crucial: processes running directly in the terminal will terminate when the session ends,
# and closing the window or ending the session will cause them to disappear. Starting them again requires waiting for a minute for `cargo` to complete.
# Here, everything is run with `nohup + disown`.
#
# ops/development/dev.sh up Start (initial startup or after modifying the Rust code)
# ops/development/dev.sh up --fast Start (skips `cargo build`, useful when modifying the frontend)
# ops/development/dev.sh up --same-origin Start, frontend and API use the same origin (see below)
# ops/development/dev.sh up --host 127.0.0.1 Backend only listens on the local machine (this is the default if the key is not specified)
# ops/development/dev.sh down Stop
# ops/development/dev.sh status Check ports and health status
# ops/development/dev.sh logs View logs
#
# `--same-origin` uses `serve_same_origin.py`: static resources and `/api` are served on the
# `STATIC_PORT`, so the browser doesn't need to connect directly to the API port. WSL2's localhost forwarding can be unreliable
# (port 40001 works, 41000 doesn't), so using the same origin reduces the number of ports that need to be forwarded.
# The downside is that it adds an extra hop and may not be necessary if there are no CORS issues.
#
# The API key is **not** written into this script; it's read at runtime from `runtime-config.local.js` (which is gitignored).
set -uo pipefail
# Enable job control: background job will be placed in their own process groups.
# `nohup` only protects against `SIGHUP`; it cannot prevent `SIGTERM` from being sent to the entire process group.
# In practice, this has been observed to terminate the called process as well (the log shows "received signal 15").
set -m

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
RUN_DIR="${TMPDIR:-/tmp}/retainpdf-dev"
STATIC_PORT=40001
API_PORT=41000
# Must match the `DEFAULT_API_KEY` in `dev_stack.py`: when using this key, the backend can only listen on the local machine.
DEFAULT_API_KEY="dev-local-key"
# `data-root` defaults to the main checkout. When developing within a worktree, this ensures that all worktrees share the same data,
# avoiding the need to re-run OCR and translation for each worktree.
DATA_ROOT="${RETAINPDF_DATA_ROOT:-$HOME/Projects/IdeaProjects/retain-pdf/data}"
# Wait up to several seconds for the backend to be ready. When upgrading the library structure, first compress and back up the entire library (the 1.4GB library took over a minute during the 2026-11-20 upgrade).
# Previously, the value was hardcoded to 60 seconds, but during the upgrade, the backend was not ready, causing the process to be terminated as a failure.
READINESS_TIMEOUT="${DEV_STACK_READINESS_TIMEOUT:-600}"

mkdir -p "$RUN_DIR"

# ---------------------------------------------------------------- Environment

load_env() {
  local cfg="$REPO/frontend/web/runtime-config.local.js"
  if [[ ! -f "$cfg" ]]; then
    echo "Unable to find $cfg — the backend cannot start without it (the API key is inside)." >&2
    return 1
  fi
  RUST_API_KEYS="$(grep -oE 'xApiKey:[[:space:]]*"[^"]*"' "$cfg" | sed 's/.*"\(.*\)"/\1/')"
  if [[ -z "$RUST_API_KEYS" ]]; then
    echo "Failed to extract xApiKey from $cfg." >&2
    return 1
  fi
  export RUST_API_KEYS
  export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
  # The default SDK cannot link with C programs (arm64e.x1), so it needs to be pointed to this.
  export SDKROOT="${SDKROOT:-/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk}"
  export PYTHONPATH="$REPO/backend/base:$REPO/backend/math:$REPO/backend/pipeline:$REPO/backend/translation:$REPO/backend/translation-agent:$REPO/backend/translation-classic:$REPO/backend/table-agent:$REPO/backend/toc-agent:$REPO/backend/ask-agent"
}

port_pids() {
  lsof -nP -iTCP:"$1" -sTCP:LISTEN 2>/dev/null | awk 'NR>1{print $2}' | sort -u
}

# ---------------------------------------------------------------- Commands

# Assemble the startup parameters for the dev_stack.
#
# This is made into a separate function **to allow for its verification**: These lines were originally embedded within
# the `cmd_up` function, which would kill ports and start background processes, making it impossible to run in tests.
# As a result, this section was not tested by anything – until it actually failed.
#
# The failure occurred as follows: macOS comes with bash 3.2, and expanding an **empty array** under `set -u` results in an
# `unbound variable` error. Therefore, `"${build_flag[@]}"` would fail directly when not using the `--fast` flag,
# which is **the path that must be taken after modifying Rust**. The error message would point to the script line number,
# making it difficult to identify the empty array issue.
# `${arr[@]+"${arr[@]}"}` is a safe way in bash 3.2: the entire expansion disappears when the array is empty.
#
# Backend listening address: the default is 0.0.0.0 (a standard practice, see test_dev_sh.py). However, if the key is still the default
# dev-local-key, dev_stack.py refuses to listen on non-local addresses ("a non-default RUST_API_KEYS
# value is required for non-loopback listening"), and `up` will fail to start. In this case, it falls back to 127.0.0.1,
# and displays a message in `up`; to use a different address, use `up --host <address>` (or the API_HOST environment variable).
api_host() {
  if [[ -n "${API_HOST:-}" ]]; then
    printf '%s' "$API_HOST"
  elif [[ ",${RUST_API_KEYS:-}," == *",$DEFAULT_API_KEY,"* || -z "${RUST_API_KEYS:-}" ]]; then
    printf '127.0.0.1'
  else
    printf '0.0.0.0'
  fi
}

stack_argv() {
  local fast="${1:-}"
  local build_flag=()
  [[ "$fast" == "--fast" ]] && build_flag=(--no-build)
  printf '%s ' --host "$(api_host)" --port "$API_PORT" --data-root "$DATA_ROOT" --no-sync \
    --readiness-timeout "$READINESS_TIMEOUT" \
    ${build_flag[@]+"${build_flag[@]}"}
  printf '\n'
}

cmd_down() {
  local killed=0
  for port in "$STATIC_PORT" "$API_PORT" 41002 42000; do
    for pid in $(port_pids "$port"); do
      kill "$pid" 2>/dev/null && killed=1
    done
  done
  # dev_stack will automatically start child processes, so we check the status by name.
  pkill -f "ops/development/dev_stack.py" 2>/dev/null && killed=1
  pkill -f "frontend/web/scripts/serve_static.py" 2>/dev/null && killed=1
  pkill -f "frontend/web/scripts/serve_same_origin.py" 2>/dev/null && killed=1
  sleep 1
  if [[ "$killed" == 1 ]]; then echo "Stopped"; else echo "It wasn't running in the first place"; fi
}

cmd_up() {
  local fast=""
  local same_origin=""
  # `${@+"$@"`: In bash 3.2, `set -u` will report an unbound error even when expanding an empty "$@",
  # which is the same issue as the empty array in `stack_argv`.
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --fast) fast="--fast" ;;
      --same-origin) same_origin=1 ;;
      --host)
        [[ $# -ge 2 ]] || { echo "--host must be followed by an address" >&2; return 2; }
        API_HOST="$2"; shift ;;
      --host=*) API_HOST="${1#--host=}" ;;
      *) echo "Unknown parameter: $1 (usage: see $0)" >&2; return 2 ;;
    esac
    shift
  done
  load_env || return 1
  if [[ -z "${API_HOST:-}" && "$(api_host)" == "127.0.0.1" ]]; then
    echo "The API key is still the default ${DEFAULT_API_KEY}, and the backend only listens on 127.0.0.1 (you need to use a different key to bind to 0.0.0.0)."
  fi
  # Stop first: The port might be occupied, preventing it from starting, and errors related to "not starting"
  # often point to other issues (previously, jobsd leftovers from the main checkout were found in 41002,
  # resulting in 502/503 errors).
  cmd_down >/dev/null

  # By default, the static files are served using the `serve_static.py` script. Use `--same-origin` to switch to `serve_same_origin.py`.
  # By forwarding both `/api` and the main application through it, the browser only needs to access a single port, namely `STATIC_PORT`.
  # Important: No need to pass the API keys directly: The `load_env` script has already exported the `RUST_API_KEYS` environment variable, and the script reads this environment variable directly
  # Prevent the "key" from appearing in the command line (visible with "ps").
  local static_entry="serve_static.py"
  local static_extra=""
  if [[ -n "$same_origin" ]]; then
    static_entry="serve_same_origin.py"
    static_extra="--api-base http://127.0.0.1:$API_PORT"
  fi

  nohup python3 "$REPO/frontend/web/scripts/$static_entry" \
    --host 0.0.0.0 --port "$STATIC_PORT" --root "$REPO/frontend/web" $static_extra \
    >"$RUN_DIR/static.log" 2>&1 &
  disown

  nohup python3 "$REPO/ops/development/dev_stack.py" $(stack_argv "$fast") \
    >"$RUN_DIR/stack.log" 2>&1 &
  disown

  echo -n "Waiting for the backend to be ready"
  for _ in $(seq 1 "$READINESS_TIMEOUT"); do
    if curl -sf -o /dev/null "http://127.0.0.1:$API_PORT/health" 2>/dev/null; then
      echo " ✓"
      cmd_status
      return 0
    fi
    if ! pgrep -f "ops/development/dev_stack.py" >/dev/null 2>&1; then
      echo " ✗"
      echo "dev_stack has exited, the last 15 lines are:"
      tail -n 15 "$RUN_DIR/stack.log"
      return 1
    fi
    echo -n "."
    sleep 1
  done
  echo " ✗ Timeout"
  tail -n 15 "$RUN_DIR/stack.log"
  return 1
}

cmd_status() {
  local health
  health="$(curl -s "http://127.0.0.1:$API_PORT/health" 2>/dev/null)"
  if [[ -n "$health" ]]; then
    python3 -c "
import json,sys
d=json.loads(sys.argv[1])['data']
print(f\" Backend rust={d['status']} jobsd={d['jobsd']} db={d['db']}\")
" "$health" 2>/dev/null || echo " Backend is running (cannot parse /health)"
  else
    echo " Backend is not running"
  fi
  local code
  code="$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$STATIC_PORT/reader.html" 2>/dev/null)"
  echo "  Static reader.html -> ${code:-not running}"
  if pgrep -f "frontend/web/scripts/serve_same_origin.py" >/dev/null 2>&1; then
    echo "  Same origin /api also goes through ${STATIC_PORT}（browser does not need to reach {API_PORT}）"
  fi
  echo "  Reader  http://127.0.0.1:$STATIC_PORT/reader.html?job_id=<JOB_ID>"
  echo "  Logs $RUN_DIR/{stack,static}.log"
}

cmd_logs() { tail -f "$RUN_DIR/stack.log" "$RUN_DIR/static.log"; }

case "${1:-status}" in
  up)     shift; cmd_up "${@+"$@"}" ;;
  argv)   stack_argv "${2:-}" ;;  # Only assembles arguments (for testing purposes), reads keys from the RUST_API_KEYS environment variable.
  down)   cmd_down ;;
  status) cmd_status ;;
  logs)   cmd_logs ;;
  *)      echo "Usage: $0 {up [--fast] [--same-origin] [--host <address>]|down|status|logs|argv [--fast]}" >&2; exit 2 ;;
esac
