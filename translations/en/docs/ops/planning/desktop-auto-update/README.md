> English translation of [docs/ops/planning/desktop-auto-update/README.md](../../../../../../docs/ops/planning/desktop-auto-update/README.md). The Chinese original is authoritative.

# Automatic Updates and Mac Signing (Starting November 2026)

The Windows and Mac desktop versions will automatically check for updates, download them in the background, and prompt the user to "restart to update." The Mac installer package will be signed with a Developer ID and notarized.

File names will follow the format `YYYYMMDD-theme.md`. New decisions will be added in new files, while existing files will be preserved without modification.

| Date       | Document                                    | Content                                                                                                                                                                                                                                                           |
|------------|---------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 2026-11-22 | [Automatic Updates and Mac Signing](20261122-Auto-Updates%20and%20Mac%20Signing.md) | Signing is handled in a separate job (sign-macos.yml) after testing.  Corrections made to Python.framework during Mac packaging.  Release builds now include more files: latest*.yml, .blockmap, and the Mac zip file.  Electron-updater is integrated into the app.  Version numbers for re-releases will be issued on the same day. |
| 2026-11-23 | [Release Notes in Download Table](20261123-Put%20Release%20Notes%20in%20the%20Downloads%20Table.md) | Assets cannot be deleted or sorted.  Release notes automatically include a download table for the three installer packages, clearly indicating that the automatic update files do not need to be downloaded. |