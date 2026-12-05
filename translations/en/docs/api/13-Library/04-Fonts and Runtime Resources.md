> English translation of [docs/api/13-书库/04-字体与运行资源.md](../../../../../docs/api/13-书库/04-字体与运行资源.md). The Chinese original is authoritative.

# Fonts and Runtime Resources

Please refer to the following API documentation for details: [API Directory · Fonts](../00-接口目录/18-字体.md) and [API Directory · Runtime Resources](../00-接口目录/19-运行资源.md).

## Fonts

```http
GET  /api/v1/fonts
```

- Returns an array of available fonts, each with the following structure: `{family, files, available}`. The results are cached on the server (for a maximum of 10 minutes if the font directory has not changed).
- Uploading fonts: `POST /api/v1/fonts/upload` (removed on 2026-11-25).  There were no clients using this endpoint, and it was called 0 times between 2026-10-18 and 2026-11-25. To add fonts, simply place the font files directly into the `<data directory>/fonts/` directory.

## Runtime Resources (Fonts, Typst - Download on Demand)

Starting on 2026-11-22. If the installation package does not include the Source Han Serif font or Typst, the backend will download them from the npm registry (using npmmirror in the Asia/Shanghai time zone) to the `<data directory>/runtime-assets/` directory during the first startup. The SHA256 checksum of each file will be verified. See the following document for details: [On-demand download of fonts and Typst](../../ops/planning/desktop-size/20261122-字体和Typst按需下载.md).

```http
GET  /api/v1/runtime-assets
POST /api/v1/runtime-assets/download
```

Returns: `{downloads_enabled, assets: [{id, title, version, state, bytes_done, bytes_total, source, error}]}`:

- `id`:  `fonts`, `typst`.
- `state`: `bundled` (included in the package) / `ready` (downloaded) / `missing` / `downloading` / `failed`.
- `source`: The source from which the file is being downloaded (`npmmirror`, `npmjs`); `error`: The reason for the failure.
- `downloads_enabled`:  Downloads are only enabled if the desktop client is configured with `RETAIN_PDF_RUNTIME_ASSETS=download`.  Docker and development environments do not download these resources, and they are typically `bundled`.

The `POST …/download` endpoint (available only to administrators for multi-user environments) retries downloading any missing or failed files in the background and immediately returns the current status.  Progress can be monitored using the `GET` endpoint.

Before rendering, the system will wait up to 5 minutes for the resources to be downloaded. If they are not available, a fallback font (DroidSansFallback) will be used (a sans-serif style, without bold titles).