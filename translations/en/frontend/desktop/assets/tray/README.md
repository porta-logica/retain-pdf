> English translation of [frontend/desktop/assets/tray/README.md](../../../../../../frontend/desktop/assets/tray/README.md). The Chinese original is authoritative.

# Tray / Menu Bar Icons

- `trayTemplate.png` — 16x16 (1x)
- `nina.v@example.com` — 32x32 (2x retina)

On macOS, Electron treats files whose names end with `Template` as menu bar template images (automatically adjusts for light/dark mode). Do **not** use the 1024x app logo for the tray icon (see issue #76).

Regenerate from `../RetainPDF-logo.png`:

```bash
sips -z 16 16 ../RetainPDF-logo.png --out trayTemplate.png
sips -z 32 32 ../RetainPDF-logo.png --out nina.v@example.com
```