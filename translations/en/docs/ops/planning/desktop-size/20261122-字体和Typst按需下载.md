> English translation of [docs/ops/planning/desktop-size/20261122-字体和Typst按需下载.md](../../../../../../docs/ops/planning/desktop-size/20261122-字体和Typst按需下载.md). The Chinese original is authoritative.

# Fonts and Typst: On-Demand Downloading

**Date:** 2026-11-22
**User Requirements:**
- The installation package should be as small as possible. Large files should be downloaded via domestic and international CDNs, and automatically downloaded after installation. The system should cache downloaded files to avoid redundant downloads.
- Background downloading should start on the first launch (not just when generating a PDF for the first time).
- In case of network disconnection, the system should use a default fallback font for rendering.
- npm packages should be published under the `@retainpdf` organization (an organization created by the user on npm).

## Current Package Contents

The following lists the size of each component in the Linux package (v2026.11.22) before and after compression (.deb, 234MB uncompressed, 733MB compressed):

| Component | Uncompressed Size | Compressed Size | Action |
|---|---|---|---|
| Electron Core | ~280MB | 84MB | Keep (Replacing the shell is a separate issue) |
| Python Standard Library and Interpreter | 76MB + Dead Code | ~40MB (including dead code) | Remove dead code (Step 1) |
| Python Third-Party Packages | 96MB | 25MB | PyMuPDF: 16MB. To be replaced later (to resolve AGPL conflicts mentioned in issue #97). |
| Fonts (Source Han Serif Regular and Bold + DroidSansFallback) | 52MB | 33MB | Source Han Serif: Download on demand. DroidSansFallback (3.8MB): Keep as a fallback for offline use. |
| Typst | 53MB | 16MB | Download on demand |
| Rust Program | 64MB | 15MB | Keep |
| Rendering Engine, Frontend, Word Export | ~60MB | 7MB | Keep |

Dead code in the Python runtime (Linux; corresponding files exist on macOS and Windows): `lib/python3.11/config-3.11-*/libpython3.11.a` (46MB).  `libpython3.11.so` and `.so.1.0` are identical (22MB each, resolved by `rsync -aL`). Build logs included: `build_output.txt` and `tools_structure.txt` (3.5MB). Removing these requires modifying `frontend/desktop/scripts/runtime-prune.mjs` and coordinating with the frontend team.

After removing the dead code, the Linux package size is expected to decrease from 234MB to approximately 170MB, with a similar reduction on other platforms.

## Next Steps

### Publishing as npm Packages

Use npm as a CDN: Use `registry.npmjs.org` for international downloads and `registry.npmmirror.com` (a Taobao mirror, automatically synchronized and reliable) for domestic downloads. This eliminates the need to set up your own object storage.

Source Han Serif uses the OFL 1.1 license, so it can be redistributed as is. Typst uses the Apache-2.0 license.

- `@retainpdf/font-source-han-serif-sc`: Includes `SourceHanSerifSC-Regular.otf`, `SourceHanSerifSC-Bold.otf`, and the OFL license text.
- `@retainpdf/typst-<platform>` (`darwin-arm64`, `linux-x64`, `win32-x64`): Includes the official Typst executables and license text for each platform.

A script will be placed in `ops/runtime-assets/` to generate these packages (fetches files, creates `package.json`, calculates sha256 hashes for the manifest). Users will then use `npm publish` to publish the packages.

### Manifest

`backend/config/runtime_assets.json` is the single source of truth (used by both Rust and Python): It contains the ID, version, npm package name and version, file paths, and sha256 hashes for each resource. Typst is separated by platform. Download sources are tried in order (starting with `npmmirror` for users in China). If the sha256 hash of a file does not match, the entire package is rejected, and the next source is tried.

### Cache

`<data directory>/runtime-assets/<ID>/<version>/`: Files are first downloaded to a temporary directory, validated, and then renamed. This ensures that either the entire file is present or it is not present at all.

When updating the software, if the manifest version has not changed, the files will not be re-downloaded. If the version has changed, new files will be downloaded, and the directories for older versions will be deleted during the next startup.

### Who Downloads and When

- After the Rust backend starts, if a resource is not included in the package and is not already cached, it will be downloaded in the background (on the first launch). The API endpoint `GET /api/v1/runtime-assets` provides the status and progress of each resource. The `POST /api/v1/runtime-assets/download` endpoint allows for manual retries. The frontend will display the download progress.
- Rendering will wait for the download to complete (with a timeout). If the download is not complete, the system will fall back to the default behavior (described below) to prevent the task from hanging.

### Finding Files (Python)

In `foundation/config/fonts.py` and `external_tools.py`, when searching for fonts and Typst, the system will first check the files included in the package, then check environment variables, and finally check the cache directory.

Files included in the package take precedence: This includes Docker images, development environments, and even old installation packages that contain fonts. The behavior will remain consistent.

### Fallback

If Source Han Serif is not available, the system will use the bundled `DroidSansFallbackFull.ttf` (a sans-serif font without bold variants) to render the document. A note will be added to the rendering report indicating that a fallback font was used.

If Typst is not available, the system will only use the default `rpr_fit` renderer. If that fails, a clear error message will be displayed, indicating that Typst is missing and that a network connection is required.

## Three-Step Plan

1. Remove dead code from the Python runtime - coordinate with the frontend team (this only changes the packaging script and does not affect existing behavior).
2. Implement the backend: manifest, download, and caching, API endpoints, rendering pre-wait, Python cache and fallback font handling. Include the packaging scripts in `ops/runtime-assets/`. The user will create an npm organization and publish the packages.
3. Implement the frontend: stop including Source Han Serif and Typst in the package (keep DroidSansFallback), remove the error message that appears when Typst is missing, and display the download progress in the settings page.