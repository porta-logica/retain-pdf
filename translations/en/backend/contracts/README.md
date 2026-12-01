> English translation of [backend/contracts/README.md](../../../../../backend/contracts/README.md). The Chinese original is authoritative.

# RetainPDF backend contracts

This directory serves as the backend-local mirror of the JSON contracts used by the Rust API, `retain-jobsd`, and the Python pipeline. (The Python AI service was removed on 2026-11-03.)
Backend code and tests must resolve contracts from `<backend-root>/contracts`, where the current backend root is `backend/`. This ensures that an extracted backend package remains testable without the parent monorepo.

The mirrored files are:

- `auth-session.v1.schema.json`
- `create-job.v1.schema.json`
- `credentials.v1.schema.json`
- `glossaries.v1.schema.json`
- `job-actions.v1.schema.json`
- `job-data.v1.schema.json`
- `job-events.v2.schema.json`
- `job-reports.v1.schema.json`
- `job-status.v1.schema.json`
- `jobs-control.v1.schema.json`
- `library-books.v1.schema.json`
- `library-documents.v1.schema.json`
- `ocr-providers.v1.schema.json`
- `platform-settings.v1.schema.json`
- `provider-probes.v1.schema.json`
- `ai-agents.v1.schema.json`
- `ask-threads.v1.schema.json`
- `translation-providers.v1.schema.json`
- `pipeline-stdout.v1.schema.json`
- `provider-error-codes.v1.schema.json`
- `reader-data.v1.schema.json`
- `refine-report.v1.schema.json`
- `token-usage.v1.schema.json`
- `translation-revisions.v1.schema.json`
- `uploads.v1.schema.json`

Within the monorepo, `contracts` remains the upstream schema package used by frontend consumers. Every mirrored JSON file must remain byte-for-byte identical to its upstream counterpart. Run the following command:

```bash
python3 backend/contracts/check_parity.py --require-upstream
```

In an extracted backend repository, the upstream directory is intentionally absent. From the extracted `backend/` root, run:

```bash
python3 contracts/check_parity.py
```

This validates that all twenty-three local contract files exist and contain valid JSON, and then explicitly skips the upstream parity check. In the monorepo, schema changes originate in `contracts`, are copied byte-for-byte here, and must pass the `--require-upstream` gate.