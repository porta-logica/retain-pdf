> English translation of [backend/pipeline/devtools/promptfoo/README.md](../../../../../../backend/pipeline/devtools/promptfoo/README.md). The Chinese original is authoritative.

# Promptfoo Debugging

The goal of this framework is not to re-run the entire book, but to narrow down the issue "why a particular translation item was not translated / downgraded / produced incorrect output" into a minimal, reproducible, comparable, and automatically recoverable loop.

The current pipeline is divided into three layers:

- Rust API debugging interface:
  - `GET /api/v1/jobs/{job_id}/reports/translation`
  - `GET /api/v1/jobs/{job_id}/translations`
  - `GET /api/v1/jobs/{job_id}/translations/{item_id}`
  - `POST /api/v1/jobs/{job_id}/translations/{item_id}/replay`
- Python single-item replay:
  - `backend/pipeline/devtools/replay_translation_item.py`
- Promptfoo fixture/eval:
  - `scan_drift.py`, `capture_case.py`, `run_eval.py`, and `promptfooconfig*.yaml` in the current directory.

## 1. Identify the Specific Item

When the local API is running, you can first check:

```bash
curl -H 'X-API-Key: retain-pdf-desktop' \
  'http://127.0.0.1:41000/api/v1/jobs/<job_id>/translations?final_status=kept_origin&q=protocol'
```

If you don't want to write a curl command, you can use:

```bash
python backend/pipeline/devtools/translation_debug_api.py \
  items \
  --job-id <job_id> \
  --final-status kept_origin \
  --q protocol
```

Or, to view a single item:

```bash
curl -H 'X-API-Key: retain-pdf-desktop' \
  'http://127.0.0.1:41000/api/v1/jobs/<job_id>/translations/<item_id>'
```

```bash
python backend/pipeline/devtools/translation_debug_api.py \
  item \
  --job-id <job_id> \
  --item-id <item_id>
```

To directly replay the current translation pipeline:

```bash
python backend/pipeline/devtools/translation_debug_api.py \
  replay \
  --job-id <job_id> \
  --item-id <item_id>
```

## 2. Scan for Saved vs. Replayed Strategy Drift

```bash
python backend/pipeline/devtools/promptfoo/scan_drift.py \
  --job-root 20260415003317-c856fe \
  --saved-final-status kept_origin \
  --limit 10
```

By default, this will:

- Filter based on the `final_status=kept_origin` side.
- Replay each candidate item individually.
- Output the items where strategy drift is detected.

To display all replayed candidates:

```bash
python backend/pipeline/devtools/promptfoo/scan_drift.py \
  --job-root 20260415003317-c856fe \
  --saved-final-status kept_origin \
  --all
```

## 3. Create a Fixture from Problematic Examples

```bash
python backend/pipeline/devtools/promptfoo/capture_case.py \
  --job-root 20260416034152-d12925 \
  --item-id p006-b014 \
  --description 'page6 red-shift paragraph untranslated' \
  --expected-contains 红移 \
  --expected-contains 荧光 \
  --required-term 551\ nm
```

By default, this will write to:

- `backend/pipeline/devtools/promptfoo/fixtures/cases.csv`
- `backend/pipeline/devtools/promptfoo/fixtures/cases/<job>--<item>.json`

This JSON case artifact will also include:

- A snapshot of the saved item.
- The current replay result.
- `policy_before` and `policy_after` information.
- A drift summary.

If you only want to record the saved side and not trigger a replay:

```bash
python backend/pipeline/devtools/promptfoo/capture_case.py \
  --job-root 20260416034152-d12925 \
  --item-id p006-b014 \
  --description 'page6 red-shift paragraph untranslated' \
  --skip-replay
```

Multi-value fields in the CSV are separated by `||` for easy editing by multiple people:

- `expected_contains`
- `required_terms`
- `forbidden_substrings`

## 4. Run Promptfoo

Prerequisites:

- Python: Use the environment of the current repository.
- `promptfoo`: Requires `Node 20.20+` or `22.22+`.

`run_eval.py` will prioritize using the current shell's `node` version. If the current version is insufficient but a compatible version is installed in `~/.nvm/versions/node`, it will automatically switch to it, so you don't need to manually use `nvm use`.

To evaluate only the current replay output:

```bash
python backend/pipeline/devtools/promptfoo/run_eval.py
```

To compare the "current replay" with the "original output saved in the job":

```bash
python backend/pipeline/devtools/promptfoo/run_eval.py --compare
```

To only validate the fixture and assertion pipeline without calling the model:

```bash
python backend/pipeline/devtools/promptfoo/run_eval.py --saved-only
```

The underlying execution is:

```bash
npx promptfoo@latest eval -c backend/pipeline/devtools/promptfoo/promptfooconfig.yaml
```

`run_eval.py` will automatically:

- Check if the fixture is empty.
- Point `PROMPTFOO_PYTHON` to the current Python.
- Inject the fixture path into `PROMPTFOO_TRANSLATION_FIXTURES`.

## Assertion Rules

The fixture currently supports several hard rules:

- Minimum output length.
- Whether Chinese characters must be present.
- Required translation phrases.
- Terms that must be preserved.
- Forbidden output fragments.
- Consistency of the number of `$...$` / `$$...$$` sequences with the source text.

These rules are located in:

- `backend/pipeline/devtools/promptfoo/assertions.py`

## GitHub CI

The repository can now directly run `current-replay` in GitHub Actions.

The corresponding workflow is:

- `.github/workflows/translation-replay.yml`

The design is divided into two layers:

- Run pure local unit tests first:
  - `test_promptfoo_case_tools.py`
  - `test_promptfoo_harness_regressions.py`
  - `test_translation_debug_tools.py`
- Then run the actual promptfoo current-replay:
  - `python backend/pipeline/devtools/promptfoo/run_eval.py`

### Why GitHub CI Doesn't Depend on `data/jobs/`

After checking out, the GitHub runner cannot access your local `data/jobs/...` directory. Therefore, case artifacts are now additionally frozen:

- Key parameters of the translate spec.
- The complete translated payload for the corresponding page.

This allows the CI to run the current replay path directly from:

- `backend/pipeline/devtools/promptfoo/fixtures/cases/*.json`

even if the job directory is not present on the runner.

### Required GitHub Secrets

The following must be configured:

- `RETAIN_TRANSLATION_API_KEY`

Purpose:

- To provide the current-replay provider with access to the model.

Forked PRs cannot access secrets, so the workflow will:

- Still run the local unit tests.
- Skip the current-replay eval that requires secrets.

### Artifacts

The workflow will upload:

- The promptfoo JSON results of the current replay.
- The current fixture CSV.
- The case artifact JSON.
- `~/.promptfoo/logs/*.log`

## Scope of Application

This toolset primarily addresses issues related to "translation strategy / fallback / keep-origin / prompt / provider output anomalies."

It does not directly address:

- OCR chunking errors.
- Continuation concatenation errors.
- Typst typesetting errors.

However, you can use this toolset to quickly determine whether the problem occurs "before" or "after" translation.