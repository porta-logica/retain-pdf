#!/usr/bin/env bash
# Fork only — job 3 of docs/ops/planning/i18n/20261126-fork-maintenance.md:
# keep translations/en/ current and translate the next documents, on a branch `translations/<date>`.
# It never changes `i18n` itself: the owner reviews the branch and says "merge".
#
# Steps:
#   1. fetch origin; in a dedicated worktree branch translations/<date> from origin/i18n
#   2. stale translations (original changed upstream) are translated again
#   3. up to RETAIN_TRANSLATE_MAX new or queued documents, taken from the areas in RETAIN_TRANSLATE_AREAS in order
#   4. engine "local" (default, free): translations/tools/translate_local.py with the local `tl` CLI (translate-local,
#      translategemma model) and the glossary translations/tools/glossary.csv; engine "claude": one headless Claude
#      call per file (stale files: only what --diff shows), allowed to write only under translations/en/
#   5. every finished file is recorded and committed at once; then --fix-links, --check, push, notify
#
# Installed as ~/.local/bin/retain-pdf-translate-docs by ops/fork/install-sync-timer.sh; run it by hand any time.
# Environment:
#   RETAIN_SYNC_REPO            main checkout (default: /home/$USER/Projects/IdeaProjects/retain-pdf)
#   RETAIN_TRANSLATE_WORKTREE   dedicated worktree (default: ~/.local/share/retain-pdf-jobs/translate, outside the
#                               project folder so an IDE or a tidy-up does not remove it during a run)
#   RETAIN_TRANSLATE_ENGINE     "local" (default: tl, runs on this machine) or "claude" (claude -p, uses the subscription)
#   RETAIN_TRANSLATE_MAX        new documents per run (default 30; stale ones are always updated)
#   RETAIN_TRANSLATE_AREAS      space-separated path prefixes, in order; "*" = everything else
#                               (default "docs/core docs/api docs/reference *")
#   RETAIN_TRANSLATE_BASE       ref to branch from (default origin/i18n; for tests)
#   RETAIN_SYNC_NO_PUSH=1       do everything except pushing
set -euo pipefail

REPO=${RETAIN_SYNC_REPO:-$HOME/Projects/IdeaProjects/retain-pdf}
WORKTREE=${RETAIN_TRANSLATE_WORKTREE:-${XDG_DATA_HOME:-$HOME/.local/share}/retain-pdf-jobs/translate}
ENGINE=${RETAIN_TRANSLATE_ENGINE:-local}
MAX=${RETAIN_TRANSLATE_MAX:-30}
AREAS=${RETAIN_TRANSLATE_AREAS:-docs/core docs/api docs/reference *}
BASE=${RETAIN_TRANSLATE_BASE:-origin/i18n}
STATE_DIR=${XDG_STATE_HOME:-$HOME/.local/state}/retain-pdf-translate
DATE=$(date +%F)
mkdir -p "$STATE_DIR"
LOG="$STATE_DIR/$DATE-$(date +%H%M%S).log"
exec > >(tee -a "$LOG") 2>&1

notify() {
  command -v notify-send >/dev/null 2>&1 && notify-send --app-name="retain-pdf translations" "$1" "$2" || true
}
# Every finished file is committed at once (see translate()). If the run breaks, push what is committed: through the
# main checkout, which shares the branch with the worktree, so this works even if the worktree directory is gone.
branch="" partial=""
fail() {
  echo "FAILED: $1"
  if [ -n "$branch" ] && [ "${RETAIN_SYNC_NO_PUSH:-}" != "1" ] \
     && [ "$(git -C "$REPO" rev-list --count "$BASE..refs/heads/$branch" 2>/dev/null || echo 0)" -gt 0 ] \
     && git -C "$REPO" push -q -u origin "$branch" 2>/dev/null; then
    partial=" Finished files were committed and pushed on $branch."
    echo "Pushed the files finished before the failure on $branch."
  fi
  notify "retain-pdf: translation job failed" "$1.$partial (log: $LOG)"
  exit 1
}
trap 'fail "unexpected error at line $LINENO"' ERR

echo "== retain-pdf translation job, $(date -Is)"
case "$ENGINE" in
  local) command -v "${RETAIN_TL:-tl}" >/dev/null 2>&1 || fail "tl (translate-local) not found" ;;
  claude) command -v claude >/dev/null 2>&1 || fail "claude CLI not found" ;;
  *) fail "unknown RETAIN_TRANSLATE_ENGINE: $ENGINE (local or claude)" ;;
esac
git -C "$REPO" fetch -q origin +refs/heads/i18n:refs/remotes/origin/i18n \
  || fail "git fetch origin failed (network or SSH agent?)"

branch="translations/$DATE"
# Taken if it is on GitHub, or checked out in another worktree (git refuses to check out a branch twice).
in_other_worktree() {
  git -C "$REPO" worktree list --porcelain | awk -v b="branch refs/heads/$1" -v w="worktree $WORKTREE" \
    '/^worktree /{cur=$0} $0==b && cur!=w {found=1} END{exit !found}'
}
if git -C "$REPO" ls-remote --exit-code --heads origin "$branch" >/dev/null 2>&1 || in_other_worktree "$branch"; then
  branch="translations/$DATE-$(date +%H%M)"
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
git reset -q --hard
git clean -qfd
git checkout -q -B "$branch" "$BASE"

STATUS="python3 translations/tools/translation_status.py"
mapfile -t stale < <($STATUS --stale | sed '/^$/d')
new=()
set -f  # "*" in AREAS is a marker, not a glob
for area in $AREAS; do
  [ "${#new[@]}" -lt "$MAX" ] || break
  [ "$area" = "*" ] && prefix="" || prefix=$area
  while IFS= read -r path; do
    [ -n "$path" ] || continue
    [ "${#new[@]}" -lt "$MAX" ] || break
    case " ${new[*]} " in *" $path "*) continue ;; esac
    new+=("$path")
  done < <($STATUS --untranslated --prefix "$prefix")
done
set +f
echo "stale: ${#stale[@]}; new: ${#new[@]} (max $MAX from: $AREAS)"
if [ "${#stale[@]}" -eq 0 ] && [ "${#new[@]}" -eq 0 ]; then
  echo "Nothing to translate."
  exit 0
fi

LOCAL="python3 translations/tools/translate_local.py"
if [ "$ENGINE" = local ]; then
  # Glossary first (import updates, never duplicates), then a tiny probe: fail early if the model is not running.
  $LOCAL --import-glossary || fail "importing the glossary into tl failed"
  probe=$(printf '测试' | "${RETAIN_TL:-tl}" translate --from zh --to en 2>&1) \
    || fail "tl does not translate (is the local model running?): $probe"
fi
TERMS=$($LOCAL --terms)

CONVENTIONS="Conventions (also in translations/README.md):
- Write the translation to the English path you are given. Translate everything: no summarising, no omitted
  sections, table rows, links, list items, or comments inside code blocks.
- Keep Markdown structure, heading levels, tables, code, commands, paths, identifiers, URLs and link targets
  byte-identical to the original; translate link text only. The script points links at the English translations
  afterwards, so never translate or change a link target yourself.
- Literal Chinese that code matches or users copy (UI strings, prompts, templates in code blocks): keep it and add the
  English in parentheses, or an English rendering right after the block.
- Terms (translations/tools/glossary.csv): $TERMS.
- The first line is: > English translation of [<original path>](<relative link from the translation to the original>). The Chinese original is authoritative.
  followed by one empty line.
- Write only the one translation file you were asked for. Do not run commands that change anything."
# Edit(path) rules cover every file-writing tool (also creating files); Write(path) rules are ignored by Claude Code
# and only print a warning at the start of each call.
TOOLS=("Read" "Glob" "Grep" "Edit(translations/en/**)"
       "Bash(python3 translations/tools/translation_status.py --diff:*)" "Bash(git show:*)" "Bash(git log:*)")

done_files=() failed_files=()

# English path for a new document: known folder names come from the manifest (--propose); only the remaining Chinese
# folder/file names are translated, by a short Claude call without tools, and validated by --set-en.
NAMING='Give the English path for a translated copy of a document in a code repository.
Translate only the Chinese parts of the path; keep everything else exactly (folders already in English, leading
numbers and dates such as "01-" or "20261126-", the file extension, the number of folders). Use short, plain English
names; no colons, slashes or other characters that are invalid in file names. Reply with the path only, one line.'
name_new() { # original path -> registers the English path; returns 1 on failure
  local path=$1 proposal answer
  if proposal=$($STATUS --propose "$path"); then
    $STATUS --set-en "$path" "$proposal" >/dev/null && return 0
    return 1
  fi
  if [ "$ENGINE" = local ]; then
    answer=$($LOCAL --name "$proposal") || return 1
    $STATUS --set-en "$path" "$answer"
    return
  fi
  answer=$(claude -p "$NAMING
Original path: $path
Proposal (Chinese parts still to translate): $proposal" --allowedTools "" 2>/dev/null | tr -d '\r' | sed '/^\s*$/d' | tail -1 | sed 's/^`//; s/`$//')
  [ -n "$answer" ] && $STATUS --set-en "$path" "$answer"
}

# The worktree vanished once in the middle of a run (2026-12-08); stop at once instead of failing every later file.
require_worktree() {
  [ -f "$WORKTREE/.git" ] && [ -f "$WORKTREE/translations/manifest.json" ] \
    || fail "the job's worktree $WORKTREE disappeared during the run"
}

# Claude may only have touched translations/en/ (the script itself changes translations/manifest.json).
# NUL-separated, unquoted paths: file names contain spaces and Chinese characters.
check_outside() {
  local outside
  outside=$(git status --porcelain=v1 -z --untracked-files=all | tr '\0' '\n' | grep -E '^.. ' | cut -c4- \
    | grep -v '^translations/en/' | grep -vx 'translations/manifest.json' || true)
  [ -z "$outside" ] || fail "files changed outside translations/en/: $outside"
}

# Local: the whole document is translated again (also for stale ones; free, and simpler than patching).
run_engine() { # prompt, original, English path
  if [ "$ENGINE" = local ]; then
    $LOCAL "$2" "$3"
  else
    claude -p "$1" --allowedTools "${TOOLS[@]}"
  fi
}

translate() { # mode(update|new), original path
  local mode=$1 path=$2 path_en prompt named=""
  require_worktree
  # A new document needs an English path, unless the manifest has one already (queued with --retranslate).
  if [ "$mode" = new ] && ! grep -qF "\"$path\": {" translations/manifest.json; then
    if ! name_new "$path"; then
      echo "-- $mode: $path: no valid English path"
      failed_files+=("$path")
      return
    fi
    named=1
  fi
  path_en=$($STATUS --en "$path")
  if [ "$mode" = update ]; then
    prompt="Update the English translation translations/en/$path_en of $path in the repository at $WORKTREE.
The Chinese original changed since it was translated. Run: python3 translations/tools/translation_status.py --diff $path
Change the translation only where the original changed (added, removed or reworded parts); leave the rest as it is.
$CONVENTIONS"
  else
    prompt="Translate the Chinese document $path in the repository at $WORKTREE into English and write it to
translations/en/$path_en (replace that file if it exists: an earlier translation was incomplete).
$CONVENTIONS"
  fi
  echo "-- $mode: $path -> $path_en"
  local out="$STATE_DIR/$ENGINE-$DATE-$(echo "$path" | tr '/' '_').txt"
  if run_engine "$prompt" "$path" "$path_en" > "$out" 2>&1 \
     && [ -s "translations/en/$path_en" ] && head -1 "translations/en/$path_en" | grep -q '^> English translation of '; then
    require_worktree
    check_outside
    # Record and commit this file now, so a later failure cannot lose it.
    $STATUS --record "$path"
    git add translations
    # An ignore rule must never drop a translation silently (upstream ignores every output/ folder, 2026-12-08).
    git ls-files --error-unmatch "translations/en/$path_en" >/dev/null 2>&1 \
      || fail "translations/en/$path_en is not added: a .gitignore rule hides it (git check-ignore -v shows which)"
    git commit -q -m "docs(translations): $mode $path" -m "Automatic translation job $DATE." \
      || fail "committing $path failed"
    done_files+=("$path")
  else
    require_worktree
    echo "   failed (see $STATE_DIR)"
    git checkout -q -- "translations/en/$path_en" 2>/dev/null || rm -f "translations/en/$path_en"
    [ -z "$named" ] || $STATUS --forget "$path"
    failed_files+=("$path")
  fi
}
for path in "${stale[@]}"; do translate update "$path"; done
for path in "${new[@]}"; do translate new "$path"; done

require_worktree
check_outside
[ "${#done_files[@]}" -gt 0 ] || fail "no file was translated (${#failed_files[@]} failed)"

# Every finished file is recorded already; now point links at the new translations (also from older ones).
$STATUS --fix-links
$STATUS --check || fail "translation check failed (manifest or English paths)"

# Sanity: a translation is roughly as long as its original (header adds 2 lines).
warnings=""
for path in "${done_files[@]}"; do
  src=$(wc -l < "$path") dst=$(wc -l < "translations/en/$($STATUS --en "$path")")
  if [ "$dst" -lt $((src * 8 / 10)) ] || [ "$dst" -gt $((src * 13 / 10 + 5)) ]; then
    warnings+="- check length: $path ($src lines -> $dst)"$'\n'
  fi
done

summary=$($STATUS | head -1)
git add translations
git commit -q --allow-empty -F - <<EOF
docs(translations): fix links; ${#done_files[@]} translation(s) updated or added (automatic $DATE)

Stale updated: ${#stale[@]} planned; new: ${#new[@]} planned (max $MAX from: $AREAS).

Translated: ${done_files[*]}
${failed_files:+Failed (not included): ${failed_files[*]}}
${warnings:+Length warnings:
$warnings}
Status after this run: $summary
EOF
echo "Committed $(git rev-parse --short HEAD) on $branch. $summary"
[ -z "$warnings" ] || printf '%s' "$warnings"

if [ "${RETAIN_SYNC_NO_PUSH:-}" = "1" ]; then
  echo "RETAIN_SYNC_NO_PUSH=1: not pushing."
  notify "retain-pdf: translations ready (not pushed)" "$branch: ${#done_files[@]} file(s); see $LOG"
  exit 0
fi
git push -q -u origin "$branch" || fail "git push failed"
url="https://github.com/$(git remote get-url origin | sed -E 's#^(git@github.com:|https://github.com/)##; s#\.git$##')/compare/i18n...$branch"
echo "Pushed $branch. Review: $url"
notify "retain-pdf: translations ready" "$branch: ${#done_files[@]} file(s)${failed_files:+, ${#failed_files[@]} failed}. Review and say \"merge\". $url"
