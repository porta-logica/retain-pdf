> English translation of [docs/ops/planning/desktop-lan-share/20261122-局域网共享.md](../../../../../../docs/ops/planning/desktop-lan-share/20261122-局域网共享.md). The Chinese original is authoritative.

# Local Network Sharing (2026-11-22)

## Background

The user wanted to use RetainPDF on their mobile device.  Implementing this on an iOS app requires embedding Python within the app (iOS doesn't allow child processes), cross-compiling PyMuPDF / pikepdf, and resolving conflicts between PyMuPDF's AGPL license and the App Store guidelines. The user abandoned this approach.  As an alternative, the desktop version runs the web frontend and backend locally, and this is securely exposed to the local network, allowing mobile and tablet devices to access it through a browser.

The user's requirements were:

- All features should be accessible from other devices (reading libraries, reading, downloading, and uploading, as well as initiating translations).
- Translation and OCR should use keys stored on the local computer, so users don't have to enter them on other devices.

## Implementation

### Dedicated Local Network Gateway (`frontend/desktop/src/main/lan-share.js`)

The local gateway (`local-gateway.js`) only listens on `127.0.0.1` and is only used by the Electron window. It includes the backend API key and all other keys.

Instead of modifying the existing gateway, a new gateway is created for local network sharing:

- It listens on `0.0.0.0:40100` (if that port is unavailable, it will try the next 20 available ports). It is disabled by default and can be enabled in the settings. The switch and access code are stored in the application data directory in `lan-share.json` (with permissions 0600). It automatically starts on each boot.
- This gateway is created alongside the local gateway within the gateway plugin (`plugins/gateway.js`). It is unavailable when using an external backend and is grayed out in the settings page.
- When disabled or the access code is reset, all existing connections are terminated (including streaming progress).

### Access Code

- The access code is included in the URL as a query parameter: `?k=<access_code>` (24-byte random string). When the page is first accessed, the browser sets an `HttpOnly; SameSite=Lax` cookie, and the browser is redirected to a page without the `k` parameter in the URL. The access code is not visible in the address bar. If a request doesn't include the cookie, it will receive a 401 error (the page displays a message prompting the user to "scan the code on your computer").
- The access code is compared using `timingSafeEqual`. The old cookie is immediately invalidated after the "reset access code" action.

### Keys Remain on the Computer

- The runtime configuration received by the page (`window.__FRONT_RUNTIME_CONFIG__`) removes the backend API key (`xApiKey`), and `apiBase` points to the local network address.
- Fields that resemble keys (e.g., `…apiKey`, `…token`, `…secret`, `…password`, and those within `developerConfig`) are replaced with placeholders: `@desktop:<path_to_field_in_configuration>`. Empty fields remain empty (the page can accurately indicate that a key is missing). The page continues to assemble requests as if the keys were already provided.
- When forwarding JSON requests, the placeholders are replaced with the actual keys stored on the computer. If the path doesn't exist, the field is not a key, the value is empty, or it's the `xApiKey` placeholder, the request will return a 400 error. The placeholders are not sent to the backend. Streaming uploads (multipart) and GET requests are forwarded as streams.
- During forwarding, the gateway adds the backend API key and removes the browser's `Origin`, `Referer`, and `Cookie` headers (the single-page backend only allows requests from the local host). The `Access-Control-Allow-Origin` header returned by the backend is also removed.
- In the frontend development directory, `runtime-config.local.js` (containing the developer's local keys) is provided. However, when accessing the application over the local network, an empty script is provided instead. Attempting to load this file will result in a 404 error. This file is not included in the packaged version (`check-frontend-bundle.mjs`).

### Interfaces Not Exposed on the Local Network

The gateway provides the backend API key to the user, effectively granting the permissions of the computer's owner (the backend session will display a notification). "All features" refer to reading books, uploading files, translations, and managing the library.  Administrative interfaces for the computer itself can only be accessed on the computer and will return a 403 error (`LAN_BLOCKED`):

- `/admin/*` (account management), `/backups*` (restoring backups will overwrite the database), `/sync*` (synchronization folders can point to any path on the computer),
- `/fonts/upload`, `/runtime-assets/download`, `/internal/*`, `/jobs/:id/files/internal/*`;
- `/credentials*` is read-only (read interfaces do not contain plaintext) and cannot be created, modified, or deleted.
- `/providers/*` only allows `GET /providers/ocr` (the list of service providers). Key validation, model listing, querying a model, and checking the balance are not exposed. The single-page backend allows connections to the local host and internal network addresses (for local Ollama and vLLM). Users on the local network can use these connections to make requests to services running on the computer or on the internal network and retrieve partial responses (SSRF). The backend will identify these situations by checking the interface list.

One potential vulnerability remains: The address for the translation interface (`base_url`) when creating a task can also be set to the local host or internal network address. The translation request is then sent from the computer, and any error messages will appear in the task events. The suggested solution from the backend is to add a flag to the request when the gateway forwards it, and the backend will block requests with the flag from the local host and internal network addresses in multi-user mode. Whether to implement this is to be determined.

Paths are first decoded, repeated slashes are merged, dot segments are parsed, the string is converted to lowercase, and then compared. Encoding, `//`, and `..` are not allowed. Attempting to execute local commands is already blocked: creating a task with `ocr.options.command` will return a 400 error. Pages opened over the local network do not display the "synchronize" or "backup" sections.

### Security Boundary (Displayed in the Settings Page)

Anyone who obtains the access code can use your keys to initiate translations and potentially redirect translation requests to other services (effectively gaining access to your keys). Therefore, the access code should only be shared with trusted devices. If the code is sent to the wrong device, click "reset access code." Only HTTP is used (there is no certificate in the local network), so anyone on the same Wi-Fi network can capture the access code cookie.

### Frontend

- A new section "Local Network Sharing" (`features/lan-share`, order 65) has been added to the settings page. This section is only displayed in the desktop single-page mode and includes: a switch, the status, a QR code for each local network address (generated using `qrcode-generator` in the main process), a button to copy the complete URL, and a button to reset the access code.
- The desktop bridge (`platform/desktop/host.ts`) includes `lanShareStatus`, `setLanShareEnabled`, and `resetLanShareToken` (IPC: `lan_share_status`, `lan_share_set_enabled`, `lan_share_reset_token`).
- When a page is opened over the local network (indicated by `lanShared: true` in the runtime configuration), a note in the "Interface Settings" section indicates that the keys are stored on that computer.

## Verification

- Gateway unit tests (`lan-share.test.mjs`): Administrative interfaces are blocked (including encoding, repeated slashes, case sensitivity, and dot segments), requests without an access code return 401, the access code sets a cookie, the page configuration does not contain the actual keys, placeholders are replaced and rejected, the `Origin` header is removed and the backend key is added, resetting the cookie returns a 401 error, disabling it prevents connections, and `runtime-config.local.js` and attempts to load the file return a 404 error.
- Panel tests (`tests/settings/lan-share-panel.test.mjs`):  On -> Address and QR code -> Copy -> Reset -> Off.
- Local tests: A temporary backend is started on a separate port and with a separate data directory. The gateway is pointed to this backend, and the page is opened from the local network IP address of the computer: Requests without an access code return 401, scanning the link redirects with a 302 error and sets a cookie, the page configuration only contains placeholders, the task list returns 200, uploading a PDF returns 200, and a headless Chrome instance displays the library correctly without showing the initial configuration prompt.

## To Do

- Implement HTTPS, a device list, and the ability to block individual devices (currently, resetting the access code blocks all devices).
- Add read-only mode.
- Specifically optimize the reading experience on mobile devices. First, identify any specific usability issues.