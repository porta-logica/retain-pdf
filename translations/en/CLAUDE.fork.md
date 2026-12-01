> English translation of [CLAUDE.fork.md](../../../../../CLAUDE.fork.md). The Chinese original is authoritative.

# Fork Rules (porta-logica/retain-pdf)

This fork of [wxyhgk/retain-pdf](https://github.com/wxyhgk/retain-pdf) is imported using the single line `@CLAUDE.fork.md` at the top of `CLAUDE.md`. All other content in `CLAUDE.md` is the upstream's text and remains unchanged, which helps minimize conflicts during upstream synchronization. **In cases of disagreement between these rules and the upstream's `CLAUDE.md`, these rules take precedence.** The upstream's rules apply in all other situations.
An English translation of the upstream's rules can be found at: [translations/en/CLAUDE.md](translations/en/CLAUDE.md).

## Language

- Respond in English; write code identifiers, commands, and paths as they are. (Overrides "Reply in Simplified Chinese only".)
- Commit messages should be in English, prefixed with `type(scope): summary`, for example, `fix(translate): …`, `refactor(api): …`.
  Merge commits should follow the format: `Merge branch 'xxx': one sentence describing what the merge brings in`.
- New fork documentation (`docs/ops/planning/i18n/`, `ops/fork/`, `translations/`, `locales/README.md`) and devlog entries should be written in English. Do not translate upstream files directly (see Translations).

## Branches

| Branch | Content | Rule |
|---|---|---|
| `main` | Exact mirror of `upstream/main` | Should never be committed to or pushed to manually; only the mirror job fast-forwards it. |
| `i18n` | `main` plus all fork-specific changes; this is the default branch on GitHub. | Receives updates from `main` via `sync/<date>` branches; work branches are merged into this branch. |
| Work branches | Each branch should contain one task, branched from `i18n`. | Push changes and open a draft PR **into `i18n`**. |

- The upstream's "merge" / "push" rules apply to `i18n`: the owner will say **"merge"** (= 合) before a branch is merged into `i18n`, and **"push"** (= 推送) before `i18n` is pushed. Each confirmation applies only to that specific action.
- After pushing `i18n`, delete the merged branch locally and on GitHub.
- The upstream's devlog rule applies: add an entry before merging; entries should be in date order; use English text.

## Scheduled Maintenance (fork only)

Details: [ops/fork/README.md](ops/fork/README.md), plan: [docs/ops/planning/i18n/20261126-fork-maintenance.md](docs/ops/planning/i18n/20261126-fork-maintenance.md).

| Job | Where, when | Output |
|---|---|---|
| 1. Mirror | GitHub Actions `.github/workflows/fork-mirror-upstream.yml`, daily 03:17 UTC | `main` branch is fast-forwarded to match the upstream's `main` branch. |
| 2. Sync | Local timer `retain-pdf-sync-i18n`, Mondays | Creates a branch `sync/<date>`: merges the upstream's `main` branch into the `i18n` branch. |
| 3. Translations | Local timer `retain-pdf-translate-docs`, Tuesdays | Creates a branch `translations/<date>`: includes stale translations and up to 10 new translations. |

Review the `sync/*` and `translations/*` branches like any other branch; check `translation_status.py --stale` after a sync.
After making changes to `ops/fork/*.sh`, rerun `ops/fork/install-sync-timer.sh`.

## Translations

- Documents and agent instructions are translated into `translations/en/<original path>`; they are never translated in place.
  `translations/manifest.json` and `translations/tools/translation_status.py` track the staleness of translations. See the conventions at: [translations/README.md](translations/README.md).
- Code comments are not mass-translated; translate them individually when requested, or only in files that are being modified by the fork.

## i18n Work

Design and decisions: [docs/ops/planning/i18n/](docs/ops/planning/i18n/README.md). UI texts are located in `locales/` (English is the source language); verify them with `python3 ops/development/check_locales.py`.

## Environment

- The GitHub CLI may be missing. If so, push branches using `git`, check the public status of runs/PRs using `curl https://api.github.com/repos/porta-logica/retain-pdf/...`, and ask the owner to open PRs or rerun jobs.
- Use `npx -y npm@11` instead of the system's npm 8 for any operation that writes to `package-lock.json` (npm 8 removes `libc` fields from the lockfile).
- The clone only fetches the `main` branch from `origin`; fetch other branches using explicit refspecs.