> English translation of [docs/ops/planning/desktop-cordis-pilot/README.md](../../../../../../docs/ops/planning/desktop-cordis-pilot/README.md). The Chinese original is authoritative.

# Pilot Project: Using Cordis in the Desktop Shell's Main Process

After reviewing DeepSeek Harness, the user wants to try out its plugin framework, Cordis. For now, it's only compatible with TypeScript/JavaScript, so we'll start by testing it in the main process of the Desktop Shell. File names will follow the format `YYYYMMDD-theme.md`. New decisions will be added in new files, while existing files will be preserved without modification.

| Date | Document | Content |
|------------|----------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 2026-10-22 | [Pilot Project: Using Cordis in the Desktop Shell's Main Process](20261022-Pilot%20Cordis%20in%20the%20Desktop%20Shell's%20Main%20Process.md) | Why test in the main process; Choosing 4.0.0-rc.12 and "vendor" instead of npm dependencies; Breaking it down into 5 plugins; Discovered Cordis behaviors; Verification; Whether to promote it and how to revert. |
