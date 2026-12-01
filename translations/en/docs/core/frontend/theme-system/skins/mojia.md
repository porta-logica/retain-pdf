> English translation of [docs/core/frontend/theme-system/skins/mojia.md](../../../../../../../docs/core/frontend/theme-system/skins/mojia.md). The Chinese original is authoritative.

# Theme: Mo Jia

This theme comes with a corresponding decoration package (`decor/mojia`) that utilizes 10 elements from the mechanism material set. It differs from the "Su Zhi" theme of the Jiangnan style in its color palette: "Mo Jia" uses warmer tones and more structured layouts, while still adhering to the principle of avoiding large areas of color.

## Color Logic

| Token        | Value       | Description                                   |
|--------------|-------------|-----------------------------------------------|
| `--bg`       | `#f2efe8`    | Warm, plain silk, distinguishing it from the cool gray of Jiangnan. |
| `--paper`    | `#faf8f1`    | Off-white, slightly warm silk texture.        |
| `--ink`      | `#26221b`    | Dark ink with a brown undertone, avoiding a bluish hue. |
| `--accent`   | `#4c6658`    | Bronze green, used for selected states and emphasis. |
| `--btn-primary-bg` | `var(--accent)` | Bronze green for the primary button and selected state, with rounded corners (8px). (Initially, a dark ink background was considered but rejected as too harsh.) |
| `--gold`     | `#8f7442`    | Bronze gold, used sparingly for small labels.    |
| `--danger`   | `#b23b32`    | A muted shade of cinnabar red, used to complement the wood tones. |

## Guidelines

1.  Large areas should only use silk and ink colors. Bronze/gold/cinnabar should only be used as small, functional accents.
2.  Mechanism elements should be provided by the decoration package; the theme itself should not include excessive textures.
3.  Background silhouettes should have an opacity of ≤ 10%. The panels below should not appear dirty (following the same rule as the Jiangnan theme).