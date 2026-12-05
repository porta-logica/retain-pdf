> English translation of [docs/ops/planning/body-typesetting/20261123-编号标题编号后空一个字.md](../../../../../../docs/ops/planning/body-typesetting/20261123-编号标题编号后空一个字.md). The Chinese original is authoritative.

# Numbering Title: Leave one character space after the number

2026-11-23. List of layout details, Level 4 "Structure", issue: "Spacing is lost after the numbering in titles."

## Problem Description

In the translated text, the numbering in titles is written as "2.2 Force Field Energy" (with a half-width space after the number). The default space in the rpr engine, when placed next to Chinese characters, occupies only 1/4 of a Chinese character, which is the same width as when no space is used. This makes the numbering appear to be directly adjacent to the title. The original book typically has a space of approximately 0.65 characters after the numbering (the median value for 303 titles in Electromagnetism).

## Solution (Engine Modification)

Replace the half-width spaces after the numbering at the beginning of titles (e.g., `2.2`, `4.32`, `12.2.6`, `A.1`, `3`, `1.`, up to three digits per number, excluding years like "2026") with full-width spaces, creating a space of one Chinese character. This is the standard practice for Chinese titles. Only modify the titles; do not change the spacing within the body text, such as "Equation 2.3."

## Result

The space after the numbering in the titles has been changed from 0.25 characters to 1 character for 254 titles in Electromagnetism and 15 titles in Computational Chemistry. The title overflow and collisions remain unchanged.