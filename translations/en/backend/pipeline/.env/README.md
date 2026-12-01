> English translation of [backend/pipeline/.env/README.md](../../../../../backend/pipeline/.env/README.md). The Chinese original is authoritative.

# Local Keys

This directory contains only the key files used during local development.

Current convention:

- `mineru.env`
  This file should contain the line `RETAIN_MINERU_API_TOKEN=...` (the old name `MINERU_API_TOKEN` is still recognized).

Notes:

- The actual `*.env` files in this directory are ignored by Git.
- This directory is only for local development and should not be included in any external releases.
- If the `--token` argument is passed on the command line, it will override any token specified in the `.env` file.