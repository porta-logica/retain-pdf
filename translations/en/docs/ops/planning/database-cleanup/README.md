> English translation of [docs/ops/planning/database-cleanup/README.md](../../../../../../docs/ops/planning/database-cleanup/README.md). The Chinese original is authoritative.

# Database Cleanup

| Date | File | Description |
|---|---|---|
| 2026-11-20 | [Database Cleanup](20261120-Database%20Cleanup.md) | Inventory of 52 tables (read-only access to both code and production databases), identification of inconsistencies, and a step-by-step plan. Step 1: Delete 10 obsolete tables (v31). Step 2: Do not proceed if there are errors. Step 3: Reduce database size (program output only retains the last portion, incremental compression, `retainpdf compact`). The database replica was reduced from 1.4GB to 537MB. Step 4: Take a snapshot of the table structure (`schema.sql`) and perform a test to ensure the production database is identical to the new database. Compare the production database to the expected state. |