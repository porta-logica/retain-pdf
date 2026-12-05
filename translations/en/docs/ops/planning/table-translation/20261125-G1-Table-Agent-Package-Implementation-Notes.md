> English translation of [docs/ops/planning/table-translation/20261125-G1表格agent建包实现记录.md](../../../../../../docs/ops/planning/table-translation/20261125-G1表格agent建包实现记录.md). The Chinese original is authoritative.

# G1: Table Agent Package Creation (Implementation Details)

> Date: 2026-11-25
> Branch: `feat/table-agent-package`
> Plan: Section G1 of the plan to "Separate the table agent into an independent package" ([Plan to separate the table agent into an independent package](20261123-Package-Table-Agent-Separately.md)). User: "Table functionality can continue" (2026-11-25).

## What was done

- A new package `backend/table-agent` (release name `retainpdf-table-agent`) was created, following the two-layer structure of agent packages:
  - Core `retainpdf_table_agent`: The `agent.py`, `cells.py`, `memory.py`, `validate.py`, and `output.py` files from T3 were moved using `git mv` and their imports were modified.
    The prompt file `table_translate_system.txt` was moved from the translation package's prompt directory to `retainpdf_table_agent/prompts/` (and loaded using `load_prompt`).
    The `contract.py` file (containing the handover format) was placed in the `ChatResult` module (previously borrowed from the fine-tuning project).  The JSON parsing function from the model response was copied verbatim into `json_text.py` (the core module cannot import the base module).
    **Only standard libraries are used**, and testing is being tracked.
  - Interface `retainpdf_table_agent_engine`: The `llm.py` file from T3 (containing `table_chat_fn`, which connects to the base module's `request_chat_content`) includes a dependency on `[engine]`.
- The calling code: the pipeline `translate/tables_stage.py` and the evaluation script `devtools/table_agent_eval.py` were modified to import the new package.  The standard translation package `public.py` had 9 table export features removed, and the `services/tables/` directory was deleted.
- The interface: backend workspace (members, dependencies, `[test]`), pipeline dependencies `retainpdf-table-agent[engine]`, `uv.lock`; Docker image (pyproject file from the export stage, `COPY` and `pip install` during runtime); development script `PYTHONPATH`; required files for the source package; CI import checks and new package tests; desktop Python packages are automatically included as workspace members (the list of required files for the release contract test includes this); dependency list was regenerated.  The files `CLAUDE.md`, backend contribution guidelines, and translation layer documentation were also modified.

## No changes in behavior

The prompts (SHA256 hashes are fixed in the tests), the prompt version `table_translate.v1`, and the cache keys have not changed. Existing table cache entries will still be hit. The JSON parsing function copied into the core module and the base module produce the same results for the same response (as verified by `tests/test_engine_wiring.py`). The 9 offline tests from T3 were moved directly to `backend/table-agent/tests` and still pass.

The statement in the plan that "`table_agent_eval.py --replay` produces identical results" has not been verified this time: the response files recorded on 11-14 are in the temporary directory on the local machine at the time, were not committed to the repository, and cannot be found now.
During the next paid test (G5), a `--record` option should be used, and the resulting files should be placed in `tests/fixtures/tables/` so that they can be used for replay and comparison.

## Improvements made

In `tests/performance/pipeline/support/offline.py`, when starting a subprocess, the `PYTHONPATH` variable was only set for the pipeline.  Since the subprocess runs in the worktree, it tests the translation code installed in the main checkout's virtual environment.  When the new package is not installed in the virtual environment, it results in a `ModuleNotFoundError` (this caused 27 tests to fail).  This has been changed to be the same as `run_translation_tests.py`, where all `retainpdf_*` packages in the current repository are listed first.  The environment tests have also been modified accordingly.

## Next steps

G2: Address the layout rules (rule checking, engine parameters `columns` / `noWrap`, and `table-layouts.v1.json`; fix rules where possible).  This will be done without incurring costs.