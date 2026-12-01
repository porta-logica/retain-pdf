> English translation of [ops/fork/README.md](../../../../../ops/fork/README.md). The Chinese original is authoritative.

# Fork Maintenance (Fork Only)

This section describes tools that exist only in this fork and are used to keep the `i18n` component synchronized with the upstream repository. See the planning document for more details: [docs/ops/planning/i18n/20261126-fork-maintenance.md](../../docs/ops/planning/i18n/20261126-fork-maintenance.md).

| Job | Location | Description |
|---|---|---|
| 1. Mirror | GitHub Actions, daily at 03:17 UTC (`.github/workflows/fork-mirror-upstream.yml`) | Fast-forwards the `main` branch to match the `upstream/main` branch. |
| 2. Integrate | Local `systemd --user` timer, every Monday at 07:30 (in this directory) | Merges the `main` branch into a new branch named `sync/<date>` from the `i18n` component, and then pushes this branch for review. |
| 3. Translations | Local `systemd --user` timer, every Tuesday at 07:30 (in this directory) | Updates existing translations and adds up to 10 new translations on a branch named `translations/<date>`, and then pushes this branch for review. |

## Job 2: Weekly `main` → `i18n` Synchronization

The `sync-i18n.sh` script operates within its own worktree (`../retain-pdf-sync`), ensuring that your local working copy remains unchanged:

1. It first fetches the `origin` repository. If the `i18n` component already contains the `main` branch, the script stops.
2. It creates a new branch named `sync/<date>` from `origin/i18n` and merges `origin/main` into it.
3. Conflicts in the devlog CSV files (where rows are appended on both sides) are resolved using the `resolve_devlog_conflict.py` script. Upstream's rows are prioritized, followed by new rows from the fork. No AI is used in this process.
4. Any other conflicts are handled using a headless instance of Claude (`claude -p`), which is only allowed to read and edit files. It is not permitted to use `git add` or `commit`, or any other Git commands. The explanation provided by Claude is included in the merge commit message. If any conflict markers remain after the resolution process, the script stops.
5. The script then performs quick checks (devlog format, `.github/scripts/tests`, translation status), commits the changes, pushes the `sync/<date>` branch, and displays a desktop notification with a link to compare the changes.

The script never modifies the `i18n` component directly. You should review the `sync/<date>` branch and approve the merge.

```bash
ops/fork/install-sync-timer.sh                          # Install/update and enable both timers (jobs 2 and 3)
ops/fork/install-sync-timer.sh --remove                 # Uninstall
systemctl --user list-timers retain-pdf-sync-i18n.timer # See the next run time
systemctl --user start retain-pdf-sync-i18n.service     # Run the script now
journalctl --user -u retain-pdf-sync-i18n.service       # View the output of past runs
ls ~/.local/state/retain-pdf-sync/                      # View logs from previous runs (including Claude's notes)
RETAIN_SYNC_NO_PUSH=1 ~/.local/bin/retain-pdf-sync-i18n # Try running without pushing
```

## Job 3: Weekly Translations

The `translate-docs.sh` script operates within its own worktree (`../retain-pdf-translate`):

1. It creates a new branch named `translations/<date>` from `origin/i18n`.
2. Every translation that has become outdated (because the original document has been updated upstream) is updated by a headless instance of Claude using `translation_status.py --diff`, making only the necessary changes.
3. Up to `RETAIN_TRANSLATE_MAX` (10) new documents are translated, in order from the specified areas: `RETAIN_TRANSLATE_AREAS` (`docs/core`, `docs/api`, `docs/reference`).
4. For each file, Claude is called once and is only allowed to write to files under `translations/en/**`. If any other changes are made, the script will fail. The script also discards files that do not have the required header line and issues warnings for translations that are significantly shorter or longer than the original.
5. The script then runs `--fix-links`, `--record`, `--check`, commits the changes, pushes them, and displays a desktop notification.

```bash
systemctl --user start retain-pdf-translate-docs.service    # Run the script now
journalctl --user -u retain-pdf-translate-docs.service      # View the output of past runs
ls ~/.local/state/retain-pdf-translate/                     # View logs from previous runs (including Claude's output per file)
RETAIN_TRANSLATE_MAX=2 RETAIN_SYNC_NO_PUSH=1 ~/.local/bin/retain-pdf-translate-docs   # Try a small test run without pushing
```

Notes:

- The timer runs while you are logged in. If your computer is turned off during a scheduled run, the process will resume the next time you log in (`Persistent=true`).
- Pushing changes uses your SSH agent from your desktop session. Claude uses your regular Claude Code login.
- After making changes to `sync-i18n.sh`, you need to run the installer again to copy the script to `~/.local/bin/`.