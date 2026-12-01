> English translation of [docs/ops/planning/desktop-auto-update/20261122-自动更新和Mac签名.md](../../../../../../docs/ops/planning/desktop-auto-update/20261122-自动更新和Mac签名.md). The Chinese original is authoritative.

# Desktop Automatic Updates and Mac Signing

2026-11-22. Users require automatic updates for the desktop application and Mac OS signing and notarization. Users already have Apple Developer ID Application certificates and an App Store Connect API key, stored in the GitHub repository under the keys `MAC_CSC_LINK`, `MAC_CSC_KEY_PASSWORD`, `APPLE_API_KEY`, `APPLE_API_KEY_ID`, and `APPLE_API_ISSUER`.

## User Requirements

- **Signing after testing:** Desktop packaging and testing should run in parallel. No keys should be touched during the packaging step (contract testing is critical). Signing should be a separate job, executed only after testing has passed.
- **Trial branches for debugging:** Pushing to the `trial/mac-sign` branch should trigger only Mac OS package creation, signing, and notarization (`mac-sign-trial.yml`), without affecting the main branch.
- **Versioning consistency:** The first release on a given day should follow the `YYYY.MM.DD` format (e.g., `2026.11.22`). Subsequent releases on the same day should be numbered sequentially: `2026.11.2201`, `2026.11.2202`, etc. Using hyphens (e.g., `2026.11.22-1`) is not allowed, as that indicates a pre-release version, which is smaller than `2026.11.22` and would prevent users with older versions from receiving the update.

## Implementation Details

### Mac OS Signing and Notarization

- `build-desktop-packages.yml`: This job creates unsigned packages and uploads `RetainPDF.app` as a tar archive, preserving soft links and executable permissions.
- `sign-macos.yml`: This job imports the keychain certificate, then uses `@electron/osx-sign` to sign each binary within the package (including the hardened runtime and `build/entitlements.mac.plist`), notarizes the package using `@electron/notarize`, and staples the notarization. It then validates that each Mach-O is signed with the Developer ID and runtime, and checks using `stapler` and `spctl`. Finally, it generates the dmg and zip files using `electron-builder --prepackaged` and creates `latest-mac.yml`. After that, the zip file is unzipped, and the signature is verified again. The keychain is then removed.
- Dmg files are no longer signed separately: Signing the dmg itself would cause a mismatch with the `latest-mac.yml` file. The applications within the dmg are already signed, notarized, and stapled.
- During initial testing, it was discovered that the `Python.framework` within the Mac OS package was consistently incorrect. The build machine's `Current` environment variable was pointing to its own Python 3.15. The cleanup script was removing it, but the packaged version (3.11) was not being removed, and there were broken links in the top-level `Python` and `Resources` directories. The process has been changed to first keep only the packaged version, then remove the old version, and finally clean up all broken links. This reduced the size of the Python framework within the Mac OS package from 273MB to 159MB.
- The Apple account must first accept the latest developer program license agreement before notarization can proceed; otherwise, it will return a 403 error (user signed on 2026-11-22).

### Releases

- `release-desktop.yml`: Both paths now include signing: The full build process uses `sign-macos-build` (after `quality-gate` and `build`), while promotions use `sign-macos-promote` (`resolve` confirms that the tests for this commit have passed, and retrieves the pre-built, unsigned `.app` for cross-platform distribution).
- Releases are platform-specific: Windows and Linux use the packaged artifacts, while Mac OS only uses the signed artifacts.
- The `release_candidate_manifest.py` file now includes an `extras` section: This includes `Setup.exe.blockmap` and `latest.yml` for Windows, and zip, `zip.blockmap`, and `latest-mac.yml` for Mac OS. During release, the `--require-extras` flag must be used, and no extras should be missing. The SHA256 checksums must match, and the SHA256SUMS file must also be included.
- Releasing these extra files allows `electron-updater` to read the `latest*.yml` files from the GitHub Release and perform incremental downloads based on the `.blockmap` files.

### Within the App

- Main process (`frontend/desktop/src/main/app-updater.js`): This is only enabled on packaged Windows and Mac OS installations. It checks for updates every 30 seconds after startup, and then every 6 hours. If a new version is available, it automatically downloads it and updates the UI. The `update_install` function calls `quitAndInstall`, which performs a normal shutdown (first finalizing any backend tasks). Users can also choose to update without clicking the button; the update will install during the next normal shutdown.
- UI: The "Check for Updates" button in the settings now uses the main process on the desktop application. A progress bar is displayed during download, and after the download is complete, the user is presented with the "Restart and Update" button. Errors during background checks are not displayed to the user; errors are only shown if the user explicitly clicks the "Check for Updates" button. For Linux, the deb package and older desktop shells, as well as the web interface, continue to check for updates on GitHub Releases and redirect the user to the download page.
- Windows: Automatic updates are possible even without signing, but the first installation may trigger a SmartScreen warning.