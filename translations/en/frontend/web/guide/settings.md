> English translation of [frontend/web/guide/settings.md](../../../../../frontend/web/guide/settings.md). The Chinese original is authoritative.

# Appearance and Command Line

![Appearance](../../../../../frontend/web/guide/images/settings/appearance.jpg)

| What you want | Click here |
|---|---|
| Change the color scheme (including dark mode) | ![Settings](../../../../../frontend/web/guide/icons/settings.svg) → ![Appearance](../../../../../frontend/web/guide/icons/appearance.svg) **Appearance** |
| Change the font used for translated PDF documents | Settings → Appearance → **Rendering Font** (generally, don't change this) |
| Use the `retainpdf` command in the terminal | Settings → Update → ![Command Line](../../../../../frontend/web/guide/icons/terminal.svg) **Install Command Line Tools** (desktop version only) |

<details>
<summary>Detailed Explanation</summary>

## Appearance

**Settings → Appearance**. Changes take effect immediately and only affect this computer.

### Color Scheme

- Basic: Classic (default, black and white), Plain, Misty Blue, Dark Night (dark mode, suitable for reading at night).
- Hundred Schools of Thought: Mohism.

The reading page also uses the color scheme selected here.

### Rendering Font

This setting determines the font used for the main text in translated PDF documents and will take effect the next time you create a new task.

Only the default Source Han Serif font can use the new typesetting engine. If you select a different font, it will revert to the old Typst typesetting engine, and a yellow warning will appear on the page. Only change this if you have a specific need.

## Command Line Tools

Only available on the desktop version (Windows does not currently support one-click installation), located under **Settings → Update**.

After installation, you can use the `retainpdf` command in the terminal to check the status, back up, synchronize, or configure API keys, models, and concurrency. The command line and the software use the same configuration file (located in `~/.retainpdf/`), so changes made in either location will be reflected in both.

1. Click "Install Command Line Tools". After installation, it will display the installation location.
2. Open the terminal and try `retainpdf status`.

If the terminal says it cannot find the command, follow the instructions to add the line `export PATH=…` to `~/.zshrc` and then open a new terminal.
</details>