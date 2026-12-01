> English translation of [docs/core/frontend/theme-system/skins/jiangnan.md](../../../../../../../docs/core/frontend/theme-system/skins/jiangnan.md). The Chinese original is authoritative.

# Theme: "Su Zhi" (ID remains `jiangnan`)

## Why the Old Version Felt "Outdated"

| Issue | Old Value Tendency | Perception |
|------|----------|------|
| Too warm base color | `#ede8e1` (Beige) | Earthy, outdated |
| Yellowish paper color | `#f7f3eb` | Cheap-looking paper yellow |
| Emphasis on greenish-bronze | `#2f6f5e` | Rusty green, gaudy |
| Accents of brick red/bright gold | Brick red + Gilding | Like a show apartment |

## Direction for Improvement

**Elegance = Large areas of cool gray + a touch of cool blue-green + clean red used sparingly.**

| Token | New Value | Explanation |
|-------|------|------|
| `--bg` | `#f1f0ed` | Cool gray, almost no yellow |
| `--paper` | `#fbfaf8` | Nearly white paper |
| `--ink` / `--muted` / `--line` | Neutral cool gray | Avoids warm yellow tones |
| `--accent` | `#2a5f57` | Cool blue-green, not olive green |
| `--selection` | `#e8efed` | Very light cool overlay |
| `--danger` | `#c23b32` | Clean red |
| `--gold` | `#8a7a5c` | Matte bronze, used only for small labels |

## Principles (Unchanged)

1. Use only gray and paper for large areas; avoid large blocks of green/gold/red.
2. Do not use ornate seals or patterns.
3. Create depth through brightness and spacing, not through dirty textures.