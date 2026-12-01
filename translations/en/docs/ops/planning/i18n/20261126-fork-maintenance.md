> English translation of [docs/ops/planning/i18n/20261126-fork-maintenance.md](../../../../../../docs/ops/planning/i18n/20261126-fork-maintenance.md). The Chinese original is authoritative.

# Fork Maintenance: English Translations, Branches, and Scheduled Agents — Proposal

Status: proposal (2026-11-26). This proposal covers the owner's points 3-5: translating the Chinese material, maintaining `main` and `i18n`, and keeping both synchronized with the upstream repository on a schedule.

## Size of the Chinese Material (measured 2026-11-26)

| Category | Files | Volume |
|---|---|---|
| Documents (`.md`, `.txt`) | 759 | ~3 MB of text; the `docs/ops/` directory alone (containing devlogs, plans, and history) has 368 files. |
| Code comments and strings | ~3,200 source files | ~52,000 lines of code containing Chinese characters (`.py` 13k, `.rs` 12k, `.mjs` 10k, `.ts` 9.5k, `.tsx` 4k, `.css` 1.5k) |
| Agent instructions | `CLAUDE.md`, a few `AGENTS.md`/skill files | relatively small, but changes frequently in the upstream repository. |

The upstream repository is very active (dozens of commits per day), so any changes we make *within* upstream files will inevitably lead to merge conflicts sooner or later. The entire proposal is based on this understanding.

## Point 3 — Translating the Chinese Material

**Principle: Never translate upstream files directly. Keep the translations separate.**

### Documents and Agent Instructions → Parallel Tree `translations/en/`

- `translations/en/<original path>` mirrors the original file (e.g., `CLAUDE.md` becomes `translations/en/CLAUDE.md`, `docs/core/contributing/backend.md` becomes `translations/en/docs/core/contributing/backend.md`).
- `translations/manifest.json` records, for each translation, the Git blob hash of the original file it was based on.
- `translations/tools/translation_status.py` compares this hash with the current version of the original file. If the hash has changed, the translation is **outdated**, and the `--diff PATH` command shows the exact changes made upstream. This allows us to only re-translate the parts that have changed.
- The upstream repository never modifies the `translations/` directory, so syncing with it will never cause conflicts in that directory.
- The order of translation (prioritizing value first): entry and contributor documentation (completed in the first batch, 15 files) → `docs/core/` (architecture) → `docs/api/` → `docs/reference/` → package READMEs → `docs/ops/` (history; translate only when needed).

### Code Comments → Avoid Mass Translation

Translating 52,000 lines of code comments would introduce conflicts with nearly every upstream synchronization. Instead:

1. **On-Demand:** Ask Claude to explain or translate a specific file or module while reading it (e.g., "translate the comments of `backend/packages/retainpdf-jobs/src/lifecycle/` into English"). No changes are written to the repository. This is the most efficient way to understand the code.
2. **In-Place, Only Where the `i18n` Refactoring Modifies Code:** For files that the `i18n` branch already modifies, translating their comments in the same edit introduces minimal additional conflict risk.
3. **Optional:** If a complete English version is desired later, generate it into a separate, untracked directory (`translations/code-en/`, ignored by Git) and never commit it to a branch.

### Agent Instructions (`CLAUDE.md`)

- The English version is located at `translations/en/CLAUDE.md` (kept up-to-date like any other document).
- Claude itself can read the Chinese `CLAUDE.md` without issues, so the original file remains the operative version.
- Fork-specific rules (e.g., English replies, the `i18n` workflow) are currently located within `CLAUDE.md` on the `i18n` branch, which will conflict every time the upstream repository edits those lines. Recommendation: move these rules to a fork-specific file called `CLAUDE.fork.md` and include a single import line `@CLAUDE.fork.md` at the top of `CLAUDE.md`. This minimizes the risk of conflicts, as a single line change is relatively easy to re-apply. (This has not been implemented yet and requires your approval.)

## Point 4 — Branches

| Branch | Content | Rule |
|---|---|---|
| `main` | Exact mirror of `upstream/main` | Never commit directly to it; only fast-forward from the upstream repository. |
| `i18n` | `main` + all fork-specific work (refactoring, translations, fork documentation) | Updated from `main` via merge; feature branches merge into it. |
| `feat/…`, `docs/…` | Each branch contains a single task, branched from `i18n` | Create pull requests **into `i18n`**, not into `main`. |

Note: The draft pull request for `feat/i18n-scaffold` must target the `i18n` branch (not `main`, as previously suggested) to maintain `main` as a clean mirror.

Merging (not rebasing) `main` into `i18n` is recommended. This preserves the history of open feature branches, and each synchronization is a single, reviewable merge commit.

## Point 5 — Scheduled Maintenance

Three jobs, ranging from mechanical to AI-assisted:

| Job | Frequency | Requires AI? | Description |
|---|---|---|---|
| 1. Mirror | Daily | No | Fast-forward `main` to `upstream/main` and push the changes to the fork. |
| 2. Integrate | Weekly (or daily) | Only on conflicts | Merge `main` into `i18n` on a branch called `sync/YYYY-MM-DD`. Run checks. Open a pull request. If merge conflicts occur, a Claude agent resolves them (following fork rules: preserving upstream behavior and re-applying fork changes) and provides explanations for each resolution in the pull request. |
| 3. Translations | Weekly | Yes | Use `translation_status.py --stale` and `--untranslated --prefix <next area>`. A Claude agent updates outdated translations using `--diff`, translates up to N new files (within a budget limit), runs `--fix-links --check`, records the changes, and opens a pull request. |

You will review and merge the pull requests; no changes are pushed to `i18n` without your approval.

### Where the Scheduled Agents Run — Options

| Option | Method | Pros | Cons |
|---|---|---|---|
| **A. GitHub Actions (recommended)** | Cron workflows; job 1 uses plain `git`; jobs 2-3 use `anthropics/claude-code-action` | Runs without your computer being on; results are delivered as pull requests; logs are available in the Actions interface. | Requires a `ANTHROPIC_API_KEY` repository secret and incurs usage-based charges; Actions must be enabled on the fork. |
| B. Local Timer | `systemd --user` timer or `cron` running `claude -p "<task>"` in a headless mode within the repository | Uses your existing Claude subscription; no secrets are stored on GitHub. | Requires your computer to be on; you must check the results locally. |
| C. Inside a Claude Session | Using `/loop` or scheduled prompts | Useful for learning. | Stops when the session ends; not suitable for ongoing maintenance. |

Estimated cost for option A: job 1 is free; job 2 only incurs costs when conflicts occur; job 3 depends on the rate of changes in the upstream repository and the per-run limit (e.g., ≤ 20 files per week). A budget limit per run is included in the job's prompt and workflow configuration.

### Proposed Rollout

1. Now: Set up the translation tree, status script, and complete the initial 15 translations (this branch).
2. Next: Implement job 1 (mirroring) as a GitHub Action - no AI involved, so no cost; learn the scheduling mechanics.
3. Then: Implement job 2 with Claude for resolving conflicts; followed by job 3.
4. Decide between option A (GitHub Actions + API key) and option B (local timer with your subscription) for jobs 2 and 3 (considering cost vs. convenience).

## Open Questions

1. Should we use option A (GitHub Actions + API key) or option B (local timer with your subscription) for the AI-powered jobs?
2. Is a daily mirroring frequency and a weekly frequency for integration and translations acceptable?
3. Should we move the fork-specific rules to `CLAUDE.fork.md` with a single import line?
4. Which documentation area should the translation job tackle next (proposed: `docs/core/`)?