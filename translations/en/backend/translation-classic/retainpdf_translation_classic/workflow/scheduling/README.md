> English translation of [backend/translation-classic/retainpdf_translation_classic/workflow/scheduling/README.md](../../../../../../../backend/translation-classic/retainpdf_translation_classic/workflow/scheduling/README.md). The Chinese original is authoritative.

# Translation Scheduling

This module is responsible for the execution mechanisms that follow the selection of translation units:

- Queue allocation
- Worker pool lifecycle
- Result queue draining
- Tail retry mechanism
- Flushing rhythm
- Scheduling metrics

It should not determine whether a specific block should be translated, construct prompts, or implement provider HTTP calls.

## Files

- `allocation.py`: Handles worker allocation in batches, defines the starting and upper limits for adaptive concurrency, and controls the prefix cache warm-up.
- `pool_specs.py`: Combines batches from different queues to define worker pool specifications.
- `tail_retry.py`: Implements the tail retry mechanism (including early draining).
- `page_order.py`, `optimization.py`: Sorts batches by page order and splits batches by page.
- `failures.py`: Generates failure results when a batch raises an unhandled exception.
- `metrics.py`, `stats.py`: Provides scheduling metrics and statistics for a single batch translation.

The actual worker startup and result queue draining loops are in the `workflow/batch_runner.py` file (which supports both sequential and parallel execution) and call the functions within this module. The determination of which units should be sent for translation is handled by `workflow/batching/pending_units.py`.