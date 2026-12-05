> English translation of [docs/ops/planning/studio-workbench/20261102-不用填接口地址和密钥.md](../../../../../../docs/ops/planning/studio-workbench/20261102-不用填接口地址和密钥.md). The Chinese original is authoritative.

# Studio No Longer Requires Entering RetainPDF Interface Address and Key

2026-11-02. Following up on [Rooted in Notes](20261102-Notes-as-the-Foundation.md).

## Why

For features like "Add Books" (selecting books from the library) and AI reading, the Studio server needs to query the RetainPDF interface. Previously, users had to enter the interface address and API key in the Studio settings under "RetainPDF."
User Suggestion: "It would be better if these were integrated and users didn't have to enter them manually."

## How It Works

The Studio server retrieves the RetainPDF information from a dedicated page, just like the reading page in "Translation," using the same source (`server/retainpdf-settings.mjs`):

- It reads the following files in order: `runtime-config.js`, `runtime-config.local.js`, and the page itself. The values from the last file read take precedence. It extracts `apiBase` and `xApiKey`.
  - The development stack's `serve_static.py` writes the backend key to `runtime-config.local.js`.
  - The desktop version stores the configuration at the end of the page.
  - For the Docker version, the key is added during the nginx forwarding process and is not present in the page.
- The configuration is read but not executed. If `apiBase` is not a hardcoded string (as it is in the development stack, where it's calculated based on the page's host), it follows the same logic as the RetainPDF frontend's `apiBase()` function:
  - HTTP pages use port 41000 on the same machine. HTTPS pages use the page's own address.
- The retrieved information is cached for 30 seconds. If the interface reports an incorrect key or a connection problem, it will attempt to retrieve the information again and query again. It's also acceptable to start Studio before RetainPDF.
- User-entered settings take precedence. The settings page displays the retrieved interface address and indicates whether the key was found.
- The key is only used on the Studio server and is not sent to the page or written to any files.

Only the Studio component is modified; RetainPDF and the backend remain unchanged.

## Verification

A standalone Studio instance with no settings entered successfully connects to the development stack. It finds the interface address (`http://127.0.0.1:41000/`), finds the key, and lists 28 books in the library.
Unit Tests: Tests cover three different ways of writing the configuration (as an object, assigned later, and as a JSON object in the desktop version), precedence rules, dynamic calculation when not hardcoded, user-entered settings taking precedence, and automatic re-retrieval after a certain time.
The tests also verify that a new attempt is made if the key is incorrect.
Browser Tests: A fake RetainPDF instance is configured in the page settings, providing a key and a page address. The "Add Books" feature then successfully selects books from the library.