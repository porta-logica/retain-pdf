# Fork maintenance (fork only)

Tools that exist only in this fork, for keeping `i18n` in step with upstream. Plan and reasoning:
[docs/ops/planning/i18n/20261126-fork-maintenance.md](../../docs/ops/planning/i18n/20261126-fork-maintenance.md).

| Job | Where | What |
|---|---|---|
| 1. Mirror | local `systemd --user` timer, daily 08:00 (`mirror-main.sh`); GitHub Actions workflow for manual runs | fast-forwards `main` to `upstream/main` |
| 2. Integrate | local `systemd --user` timer, Mondays 08:30 (this directory) | merges `main` into a new branch `sync/<date>` from `i18n`, pushes it for review |
| 3. Translations | local `systemd --user` timer, Tuesdays 08:30 (this directory) | translates stale documents again and up to 30 new ones locally (tl) on a branch `translations/<date>`, pushes it for review |

## Job 1: daily mirror of upstream main

`mirror-main.sh` fetches upstream's `main` and the fork's `main` (refs only: no checkout, no worktree) and pushes
upstream's commit to the fork's `main` when that is a fast-forward. If the fork's `main` has commits upstream does
not have, it stops and notifies instead of overwriting. Pushing uses your SSH key, which may also push workflow
changes. The GitHub Actions schedule (`.github/workflows/fork-mirror-upstream.yml`) never fired; the workflow stays
for manual runs (Actions → "Fork mirror upstream main" → Run workflow).

```bash
systemctl --user start retain-pdf-mirror-main.service       # run now
journalctl --user -u retain-pdf-mirror-main.service         # past runs
RETAIN_SYNC_NO_PUSH=1 ~/.local/bin/retain-pdf-mirror-main   # report only
```

## Job 2: weekly main → i18n sync

`sync-i18n.sh` works in its own worktree (`~/.local/share/retain-pdf-jobs/sync`, outside the project folder), so your
checkouts are never touched:

1. fetches `origin`; stops if `i18n` already contains `main`;
2. branches `sync/<date>` from `origin/i18n` and merges `origin/main`;
3. devlog CSV conflicts (both sides append rows) are resolved by `resolve_devlog_conflict.py` — upstream's rows,
   then the fork's new rows; no AI;
4. any other conflict goes to headless Claude (`claude -p`) with read/edit tools only (no `git add`/`commit`,
   no other commands); its explanation goes into the merge commit message; leftover conflict markers stop the run;
5. runs quick checks (devlog format, `.github/scripts/tests`, translation status), commits, pushes `sync/<date>`
   and shows a desktop notification with the compare link.

It never changes `i18n`: review the `sync/<date>` branch and say "merge" (合).

```bash
ops/fork/install-sync-timer.sh                          # install/update + enable all timers (jobs 1, 2 and 3)
ops/fork/install-sync-timer.sh --remove                 # uninstall
systemctl --user list-timers retain-pdf-sync-i18n.timer # next run
systemctl --user start retain-pdf-sync-i18n.service     # run now
journalctl --user -u retain-pdf-sync-i18n.service       # output of past runs
ls ~/.local/state/retain-pdf-sync/                      # one log per run (+ Claude's notes)
RETAIN_SYNC_NO_PUSH=1 ~/.local/bin/retain-pdf-sync-i18n # try without pushing
```

## Job 3: weekly translations

`translate-docs.sh` works in its own worktree (`~/.local/share/retain-pdf-jobs/translate`). Every finished file is
recorded and committed at once; if a run breaks (even if the worktree disappears), the files finished so far are pushed:

1. branches `translations/<date>` from `origin/i18n`;
2. every stale translation (original changed upstream) is translated again;
3. up to `RETAIN_TRANSLATE_MAX` (30) new or queued (`--retranslate`) documents are translated, taken in order from
   `RETAIN_TRANSLATE_AREAS` (`docs/core docs/api docs/reference *`, `*` = everything else);
4. new documents get an English path first: known folder names from the manifest, the remaining Chinese names
   translated (`translate_local.py --name`), validated and registered by `--set-en`;
5. engine `local` (default, free): `translations/tools/translate_local.py` with the local `tl` CLI and the glossary
   `translations/tools/glossary.csv` (link targets protected, documents translated in chunks, a lost link fails the
   document); engine `claude` (`RETAIN_TRANSLATE_ENGINE=claude`): one `claude -p` call per file, writes limited to
   `translations/en/**`. The script fails the run if anything outside `translations/en/` (except the manifest)
   changed, drops files without the header line, and warns about translations much shorter or longer than the original;
6. `--record`, then `--fix-links` (links to the new translations too), `--check`, commit, push, notification.

```bash
systemctl --user start retain-pdf-translate-docs.service    # run now
journalctl --user -u retain-pdf-translate-docs.service      # past runs
ls ~/.local/state/retain-pdf-translate/                     # logs + Claude's output per file
RETAIN_TRANSLATE_MAX=2 RETAIN_SYNC_NO_PUSH=1 ~/.local/bin/retain-pdf-translate-docs   # small trial, no push
```

Notes:

- The timer runs while you are logged in; a run missed because the PC was off happens at the next login
  (`Persistent=true`).
- Pushing uses your SSH agent from the desktop session; Claude uses your normal Claude Code login.
- After changing `sync-i18n.sh`, run the installer again (it copies the script to `~/.local/bin/`).
