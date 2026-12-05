> English translation of [docs/ops/planning/desktop-size/20261122-npm包自动发布.md](../../../../../../docs/ops/planning/desktop-size/20261122-npm包自动发布.md). The Chinese original is authoritative.

# Automatic Publication of Fonts and Typst npm Packages

**Date:** 2026-11-22
**User:** "Can this be automated? I don't want to have to do it manually every time."

## Implementation

The `.github/workflows/publish-runtime-assets.yml` file automatically triggers a build (and can also be triggered manually) when changes are made to `backend/config/runtime_assets.json` or files within the `ops/runtime-assets/` directory and merged into the `main` branch.  It generates packages based on a manifest (`ops/runtime-assets/build_npm_packages.py`, which verifies the sha256 checksum for each file). Packages with versions already present on npm are skipped; the remaining packages are published using `npm publish`.

This uses npm's Trusted Publishing feature (via GitHub Actions' OIDC) to avoid storing the npm token in the repository and to bypass the need for verification codes during publication. npm only recognizes registered repositories and workflow files.

## One-Time Setup

1. The initial version was published manually (Trusted Publishing must be registered within the "Settings" page for each existing package): On 2026-11-22, the user manually published 4 packages using `npm publish` in their local terminal.
2. On npmjs.com, for each package (`@retainpdf/font-source-han-serif-sc`, `@retainpdf/typst-darwin-arm64`, `@retainpdf/typst-linux-x64`, `@retainpdf/typst-win32-x64`), navigate to Settings → Trusted Publisher → GitHub Actions and enter the following:
   - Organization or user: `wxyhgk`
   - Repository: `retain-pdf`
   - Workflow filename: `publish-runtime-assets.yml`
   - Environment: Leave blank.

To update fonts or Typst versions in the future: Modify the manifest (update the version number, sha256 checksum, and size; ensure `package_version` is updated), merge the changes into the `main` branch, and the CI will automatically publish the packages.