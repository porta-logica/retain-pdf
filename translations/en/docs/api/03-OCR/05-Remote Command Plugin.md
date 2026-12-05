> English translation of [docs/api/03-OCR/05-remote-command插件.md](../../../../../docs/api/03-OCR/05-remote-command插件.md). The Chinese original is authoritative.

# remote_command Plugin

The `remote_command` plugin is used to integrate new remote OCR services without incorporating the third-party submit/poll/download state machine into the main Rust process.

## Design Principles

- The backend is only responsible for starting the plugin command, passing in the source, options, credentials, and artifact paths.
- The plugin command is responsible for submitting, polling, downloading, and retrying the remote API.
- The main workflow only consumes the source PDF and `document.v1.json`.

## Configuration Example

```json
{
  "providers": {
    "my_remote_ocr": {
      "display_name": "My Remote OCR",
      "kind": "remote_command",
      "credential": {
        "field": "credential",
        "env": "RETAIN_MY_REMOTE_OCR_TOKEN",
        "required_for": ["remote_url", "local_upload"]
      },
      "options": {
        "command": {
          "type": "string",
          "default": "python /path/to/my_remote_ocr.py"
        },
        "raw_provider": {
          "type": "string",
          "default": "generic_flat_ocr"
        }
      }
    }
  }
}
```

The `command` and `raw_provider` can only be defined by the server: it only recognizes the default values in the configuration and environment variables. If `ocr.options` in the task request contains values, an error (400) will occur (`ocr.options.command is server-owned; ...`, October 22, 2026, see [local-command plugin](04-Local%20Command%20Plugin.md)).

Options that include `env` in the configuration are also, by default, only configurable by the server. To allow clients to specify these values, write `"client_settable": true` within the option (this is not valid for `command` and `raw_provider`).

## Credentials

Credentials for a configured command provider can come from:

- `ocr.options.credential`
- `ocr.options.token`
- `ocr.options.api_key`
- `credential.env` in the provider configuration

The worker will write the parsed credentials to:

```text
RETAIN_OCR_CREDENTIAL
```

If `credential.env` is configured, the plugin can also read its own environment variables.

## URL Input Contract

When a task uses `source.file_url`:

- `RETAIN_OCR_SOURCE_URL` will contain the original URL.
- `RETAIN_OCR_SOURCE_PDF` may be empty.
- The plugin must write the final source PDF to `RETAIN_OCR_SOURCE_DIR`.

If the plugin does not write the source PDF, the task will fail because subsequent translation and rendering require a local source artifact. It must be a valid, openable PDF.

When the raw payload is returned, the backend will scale the coordinates to PDF points based on the size of each page (starting October 29, 2026).