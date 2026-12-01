> English translation of [docs/reference/icon-design/deliverables/svg/instruments/README.md](../../../../../../../../docs/reference/icon-design/deliverables/svg/instruments/README.md). The Chinese original is authoritative.

# Scientific Instrument Line Icons (RetainPDF)

Academic/Experimental UI icons, **not** Chinese landscape symbols.

| File | Meaning | Suggested Use Cases |
|---|---|---|
| `instrument-microscope.svg` | Microscope | Empty state, OCR/reading related |
| `instrument-flask.svg` | Erlenmeyer flask | Chemistry/experimental labels |
| `instrument-atom.svg` | Atomic orbital | Scientific themes, AI analysis |
| `instrument-spectrum.svg` | Spectrum/signal | Data, charts, analysis |
| `instrument-telescope.svg` | Telescope | Exploration, discovery |
| `instrument-balance.svg` | Balance | Comparative reading, comparison |

## Specifications

- `viewBox="0 0 24 24"`
- `stroke="currentColor"` `fill="none"` (except for the center point of the atom)
- `stroke-width="1.6"` (rounded)

When integrating, use CSS `color: var(--ink)` or `var(--accent)`. Do not hardcode colors.

## Origin

- Generated line icons by **Kimi CLI** (2026-07-21), saved to this directory.
- Specifications: `currentColor` / 24x24 / stroke 1.6.

Preview: Open any `.svg` file in a browser, or apply `color: #1d1d1f` to the icon within the UI to view it.