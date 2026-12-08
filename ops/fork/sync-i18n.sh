#!/usr/bin/env bash
# Fork only — job 2 of docs/ops/planning/i18n/20261126-fork-maintenance.md:
# merge the mirrored upstream `main` into `i18n` on a new branch `sync/<date>`, push it, and report.
# It never changes `i18n` itself: the owner reviews the branch and says "merge".
#
# Steps:
#   1. fetch origin; stop if origin/i18n already contains origin/main
#   2. in a dedicated worktree, branch sync/<date> from origin/i18n and merge origin/main
#   3. devlog CSV conflicts -> ops/fork/resolve_devlog_conflict.py (no AI)
#   4. any other conflicts -> headless Claude (`claude -p`) with read/edit tools only; it explains each resolution
#   5. quick checks (devlog format, .github script tests, translation status), commit, push, notify
#
# Installed as ~/.local/bin/retain-pdf-sync-i18n by ops/fork/install-sync-timer.sh; run it by hand any time.
# Environment:
#   RETAIN_SYNC_REPO       main checkout (default: /home/$USER/Projects/IdeaProjects/retain-pdf)
#   RETAIN_SYNC_WORKTREE   dedicated worktree (default: ~/.local/share/retain-pdf-jobs/sync, outside the project folder)
#   RETAIN_SYNC_NO_AI=1    do not call Claude; stop and report if non-devlog conflicts remain
#   RETAIN_SYNC_NO_PUSH=1  do everything except pushing (for trying it out)
#   RETAIN_SYNC_BASE / RETAIN_SYNC_UPSTREAM   refs to merge into / from (default origin/i18n / origin/main; for tests)
#   RETAIN_SYNC_RESOLVER   devlog resolver to use (default: the one in the branch being merged; for tests)
set -euo pipefail

REPO=${RETAIN_SYNC_REPO:-$HOME/Projects/IdeaProjects/retain-pdf}
WORKTREE=${RETAIN_SYNC_WORKTREE:-${XDG_DATA_HOME:-$HOME/.local/share}/retain-pdf-jobs/sync}
STATE_DIR=${XDG_STATE_HOME:-$HOME/.local/state}/retain-pdf-sync
BASE=${RETAIN_SYNC_BASE:-origin/i18n}
UPSTREAM=${RETAIN_SYNC_UPSTREAM:-origin/main}
DATE=$(date +%F)
mkdir -p "$STATE_DIR"
LOG="$STATE_DIR/$DATE-$(date +%H%M%S).log"
exec > >(tee -a "$LOG") 2>&1

notify() { # title, body
  command -v notify-send >/dev/null 2>&1 && notify-send --app-name="retain-pdf sync" "$1" "$2" || true
}
fail() {
  echo "FAILED: $1"
  notify "retain-pdf: main → i18n sync failed" "$1 (log: $LOG)"
  exit 1
}
trap 'fail "unexpected error at line $LINENO"' ERR

echo "== retain-pdf main -> i18n sync, $(date -Is)"
# Explicit refspecs: the clone may fetch only main from origin (single-branch), and origin/i18n must be current.
git -C "$REPO" fetch -q origin \
  +refs/heads/main:refs/remotes/origin/main +refs/heads/i18n:refs/remotes/origin/i18n \
  || fail "git fetch origin failed (network or SSH agent?)"

if git -C "$REPO" merge-base --is-ancestor "$UPSTREAM" "$BASE"; then
  echo "i18n already contains main ($(git -C "$REPO" rev-parse --short "$UPSTREAM")); nothing to do."
  exit 0
fi
behind=$(git -C "$REPO" rev-list --count "$BASE..$UPSTREAM")
echo "i18n is $behind commit(s) behind main."

branch="sync/$DATE"
if git -C "$REPO" ls-remote --exit-code --heads origin "$branch" >/dev/null 2>&1; then
  branch="sync/$DATE-$(date +%H%M)"
fi

# The worktree must be a real git worktree of $REPO. A leftover directory (e.g. emptied by hand, or its worktree
# removed with `git worktree remove` but the directory kept) is replaced when empty; anything else stops the run.
is_worktree() { [ -d "$1" ] && [ "$(git -C "$1" rev-parse --show-toplevel 2>/dev/null)" = "$(cd "$1" && pwd -P)" ]; }
if ! is_worktree "$WORKTREE"; then
  git -C "$REPO" worktree prune
  if [ -d "$WORKTREE" ] && [ -z "$(ls -A "$WORKTREE")" ]; then
    rmdir "$WORKTREE"
  fi
  [ ! -e "$WORKTREE" ] || fail "$WORKTREE exists but is not a git worktree; move it away and run again"
  mkdir -p "$(dirname "$WORKTREE")"
  git -C "$REPO" worktree add -q --detach "$WORKTREE" "$BASE"
fi
cd "$WORKTREE"
git merge --abort >/dev/null 2>&1 || true
git reset -q --hard
git clean -qfd
git checkout -q -B "$branch" "$BASE"

resolutions=""
if git merge --no-ff --no-commit "$UPSTREAM" >/dev/null 2>&1; then
  echo "Merged without conflicts."
else
  mapfile -t conflicts < <(git diff --name-only --diff-filter=U)
  [ "${#conflicts[@]}" -gt 0 ] || fail "merge failed without conflicts"
  echo "Conflicts: ${conflicts[*]}"

  devlogs=() generated=() others=()
  for path in "${conflicts[@]}"; do
    case "$path" in
      docs/ops/devlog/*.csv) devlogs+=("$path") ;;
      frontend/web/dist/*|frontend/web/*.html|frontend/web/src/platform/generated/app-version.ts|package-lock.json)
        generated+=("$path") ;;
      *) others+=("$path") ;;
    esac
  done
  if [ "${#generated[@]}" -gt 0 ]; then
    # Build output and lockfile: take upstream's version (or its deletion); rebuilt from the merged sources below.
    for path in "${generated[@]}"; do
      if git cat-file -e ":3:$path" 2>/dev/null; then
        git checkout -q --theirs -- "$path" && git add -- "$path"
      else
        git rm -q --cached -- "$path" >/dev/null 2>&1 || true
        rm -f -- "$path"
      fi
    done
    resolutions+="- generated files (${#generated[@]}): took upstream's version, then rebuilt from the merged sources"$'\n'
  fi
  if [ "${#devlogs[@]}" -gt 0 ]; then
    python3 "${RETAIN_SYNC_RESOLVER:-ops/fork/resolve_devlog_conflict.py}" "${devlogs[@]}"
    git add -- "${devlogs[@]}"
    resolutions+="- devlog: kept upstream's rows plus the fork's new rows (${devlogs[*]})"$'\n'
  fi

  if [ "${#others[@]}" -gt 0 ]; then
    [ "${RETAIN_SYNC_NO_AI:-}" != "1" ] || fail "conflicts need a human or Claude: ${others[*]}"
    command -v claude >/dev/null 2>&1 || fail "claude CLI not found; conflicts: ${others[*]}"
    echo "Asking Claude to resolve: ${others[*]}"
    # Quoted heredoc: nothing in the template is expanded or executed by the shell.
    template=$(cat <<'PROMPT'
You are resolving a git merge in progress in WORKTREE_PATH: upstream's main (origin/main, "theirs") is being merged into this fork's i18n branch ("ours").
Conflicted files: CONFLICTED_FILES

Rules:
- Upstream owns its code and docs: keep upstream's version of upstream content, then re-apply the fork's intent on top of it.
- Fork-only content must be kept: translations/, ops/fork/, locales/, .github/workflows/fork-*, docs/ops/planning/i18n/, CLAUDE.fork.md, and the single import line @CLAUDE.fork.md near the top of CLAUDE.md.
- Use git show :1:<path> (base), :2:<path> (ours/fork), :3:<path> (theirs/upstream) and git log to understand both sides.
- Edit only the conflicted files; remove every conflict marker. Do not run git add, git commit or any other command that changes state.
- If a conflict cannot be resolved safely, leave its markers in place and say why.
Finally print, for each file, one or two lines: what each side changed and how you resolved it.
PROMPT
)
    prompt=${template//WORKTREE_PATH/$WORKTREE}
    prompt=${prompt//CONFLICTED_FILES/${others[*]}}
    if ! claude -p "$prompt" \
        --allowedTools "Read" "Edit" "Grep" "Glob" "Bash(git show:*)" "Bash(git diff:*)" "Bash(git log:*)" "Bash(git status:*)" \
        > "$STATE_DIR/claude-$DATE.txt"; then
      fail "Claude exited with an error; see $STATE_DIR/claude-$DATE.txt"
    fi
    cat "$STATE_DIR/claude-$DATE.txt"
    for path in "${others[@]}"; do
      if grep -qE '^(<<<<<<<|=======|>>>>>>>)( |$)' -- "$path"; then
        fail "conflict markers left in $path; Claude's notes: $STATE_DIR/claude-$DATE.txt"
      fi
    done
    git add -- "${others[@]}"
    resolutions+="- resolved by Claude: ${others[*]}"$'\n'"$(sed 's/^/  /' "$STATE_DIR/claude-$DATE.txt")"$'\n'
  fi
fi

# Rebuild committed build output when the merge touched the frontend: upstream's dist/ lacks the fork's
# frontend changes (e.g. i18n), and the lockfile must keep the fork's extra packages. npm 11 (not the system
# npm 8, which drops libc fields from the lockfile).
if git diff --cached --name-only HEAD | grep -qE '^(frontend/|contracts/|package-lock.json)'; then
  echo "== rebuilding frontend build output"
  npm11() { npx -y npm@11 "$@" --ignore-scripts --no-audit --no-fund; }
  npm11 install >/dev/null 2>&1 || fail "npm install failed"
  for dir in contracts frontend/packages/*; do
    if [ -f "$dir/package.json" ] && grep -q '"build"' "$dir/package.json"; then
      (cd "$dir" && npx -y npm@11 run build >/dev/null 2>&1) || fail "build failed in $dir"
    fi
  done
  (cd frontend/web && node scripts/generate-i18n-catalogs.mjs >/dev/null && node scripts/build-js-bundle.mjs >/dev/null 2>&1 \
    && node scripts/stamp-cache-version.mjs >/dev/null) || fail "frontend bundle build failed"
  git add -A -- frontend/web/dist frontend/web/*.html frontend/web/src/platform/generated package-lock.json
  resolutions+="- rebuilt frontend/web/dist and cache stamps from the merged sources"$'\n'
fi

echo "== quick checks"
checks=""
python3 ops/development/check_devlog.py >/dev/null && checks+="devlog format OK; " || fail "devlog format check failed"
if python3 -m pytest --version >/dev/null 2>&1; then
  python3 -m pytest -q .github/scripts/tests >/dev/null && checks+=".github script tests OK; " || fail ".github script tests failed"
else
  checks+=".github script tests not run (no pytest); "
fi
translations=$(python3 translations/tools/translation_status.py 2>/dev/null | head -1 || echo "translation status unavailable")
checks+="translations: $translations"

git commit -q -F - <<EOF
Merge branch 'main' into i18n: bring in $behind upstream commit(s) (automatic sync $DATE)

${resolutions:-No conflicts.}
Checks: $checks
EOF
echo "Committed $(git rev-parse --short HEAD) on $branch. $checks"
python3 translations/tools/translation_status.py --stale 2>/dev/null | sed 's/^/stale translation: /' || true

if [ "${RETAIN_SYNC_NO_PUSH:-}" = "1" ]; then
  echo "RETAIN_SYNC_NO_PUSH=1: not pushing."
  notify "retain-pdf: sync ready (not pushed)" "$branch: $behind upstream commit(s); see $LOG"
  exit 0
fi
git push -q -u origin "$branch" || fail "git push failed"
url="https://github.com/$(git remote get-url origin | sed -E 's#^(git@github.com:|https://github.com/)##; s#\.git$##')/compare/i18n...$branch"
echo "Pushed $branch. Review: $url"
notify "retain-pdf: main → i18n sync ready" "$branch: $behind upstream commit(s). Review and say \"merge\". $url"
