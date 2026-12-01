> English translation of [backend/pipeline/devtools/tests/translation/golden_replay/README.md](../../../../../../../../backend/pipeline/devtools/tests/translation/golden_replay/README.md). The Chinese original is authoritative.

# Translation Replay Golden Cases

This directory contains a list of reproducible translation regression test cases and de-identified test fixtures. It should not contain actual API keys.

## Purpose

- Reproduce model-returned protocol shells/JSON shells.
- Reproduce cases of empty translations being downgraded.
- Reproduce instances of English text remaining untranslated.
- Reproduce cases of technical terms being mistranslated or incorrectly skipped.

## Running Instructions

Prioritize using existing tools:

```bash
python3 backend/pipeline/devtools/replay_translation_item.py --case <case-json>
```

If the test case originates from a real job, first de-identify and save it as a case artifact using the promptfoo capture tool, and then add it to the manifest in this directory. Do not submit `sk-*`, PaddleOCR tokens, complete user files, or unde-identified job data to this directory.

## File Conventions

- `manifest.json` is the index of the test cases.
- `cases/*.json` stores the de-identified input for each individual test case.
- Each test case must have an `id`, `category`, `expected`, `fixture`, or `source_artifact`.