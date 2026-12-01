> English translation of [docs/ops/planning/test-speed/README.md](../../../../../../docs/ops/planning/test-speed/README.md). The Chinese original is authoritative.

# Speed Optimization Tests

| Date | File | Description |
|---|---|---|
| 2026-10-30 | [Speed Optimization Tests](./20261030-Speed Optimization Tests.md) | The 5-way review test takes a long time due to: slow SQLite memory statistics locking, redundant parsing during architecture checks, sample reconstruction, real-world wait times, and individual compilation by Typst. The optimization will be implemented in 5 steps based on the potential benefits. In addition, three real issues will be fixed, and approximately 40 unnecessary tests will be removed. |