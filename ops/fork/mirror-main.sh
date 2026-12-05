#!/usr/bin/env bash
# Fork only — job 1 (local): fast-forward the fork's `main` on GitHub to upstream's `main`.
# Daily systemd user timer (retain-pdf-mirror-main). It replaces the GitHub Actions schedule, which never fired;
# .github/workflows/fork-mirror-upstream.yml stays for manual runs.
#
# Only refs are fetched and pushed: no checkout, no worktree, your working copies are not touched.
# Pushing uses your SSH key (it may change workflow files, which GitHub's own token may not).
# Never overwrites: if the fork's main has commits upstream does not have, it stops and notifies.
#
# Installed as ~/.local/bin/retain-pdf-mirror-main by ops/fork/install-sync-timer.sh; run it by hand any time.
# Environment:
#   RETAIN_SYNC_REPO       main checkout (default: /home/$USER/Projects/IdeaProjects/retain-pdf)
#   RETAIN_UPSTREAM_URL    upstream repository (default: https://github.com/wxyhgk/retain-pdf.git)
#   RETAIN_SYNC_NO_PUSH=1  report only
set -euo pipefail

REPO=${RETAIN_SYNC_REPO:-$HOME/Projects/IdeaProjects/retain-pdf}
UPSTREAM_URL=${RETAIN_UPSTREAM_URL:-https://github.com/wxyhgk/retain-pdf.git}
STATE_DIR=${XDG_STATE_HOME:-$HOME/.local/state}/retain-pdf-mirror
mkdir -p "$STATE_DIR"
LOG="$STATE_DIR/$(date +%F-%H%M%S).log"
exec > >(tee -a "$LOG") 2>&1

notify() {
  command -v notify-send >/dev/null 2>&1 && notify-send --app-name="retain-pdf mirror" "$1" "$2" || true
}
fail() {
  echo "FAILED: $1"
  notify "retain-pdf: mirroring main failed" "$1 (log: $LOG)"
  exit 1
}
trap 'fail "unexpected error at line $LINENO"' ERR

echo "== retain-pdf mirror upstream main -> fork main, $(date -Is)"
cd "$REPO"
# Explicit refspecs into dedicated refs: independent of the clone's remote configuration.
git fetch -q "$UPSTREAM_URL" +refs/heads/main:refs/fork-mirror/upstream-main \
  || fail "fetching upstream failed (network?)"
git fetch -q origin +refs/heads/main:refs/remotes/origin/main \
  || fail "fetching origin failed (network or SSH agent?)"

fork=$(git rev-parse refs/remotes/origin/main)
upstream=$(git rev-parse refs/fork-mirror/upstream-main)
echo "fork main ${fork:0:9}, upstream main ${upstream:0:9}"
if [ "$fork" = "$upstream" ]; then
  echo "Already up to date."
  exit 0
fi
git merge-base --is-ancestor "$fork" "$upstream" \
  || fail "the fork's main has commits that upstream does not have; it must stay a pure mirror (not overwritten)"
count=$(git rev-list --count "$fork..$upstream")
if [ "${RETAIN_SYNC_NO_PUSH:-}" = "1" ]; then
  echo "RETAIN_SYNC_NO_PUSH=1: would fast-forward main by $count commit(s)."
  exit 0
fi
git push -q origin "$upstream:refs/heads/main" || fail "git push failed"
git update-ref refs/remotes/origin/main "$upstream"
echo "Fast-forwarded the fork's main by $count commit(s) to ${upstream:0:9}."
