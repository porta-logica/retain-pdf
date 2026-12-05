> English translation of [docs/reference/font-scaling/密度.md](../../../../../docs/reference/font-scaling/密度.md). The Chinese original is authoritative.

# How is Density Determined?

Imagine a text box as a cardboard box. "Density" essentially answers the question:

**When the translated text, with its current font size and line spacing, is placed inside this box, is it loose, just right, or already overloaded?**

This question seems straightforward, but implementing it in code usually involves more than just one metric. This is because "tightness" has at least two layers of meaning:

- Has the content itself become longer?
- Does the box have the capacity to accommodate this content?

Therefore, in the current implementation, density is not a single constant but is determined by a combination of functions.

---

## I. Conclusion: We're Actually Looking at Two Types of Density

In the current implementation, what's most relevant to "density" isn't a single function, but rather two metrics:

1. **Length Density**
   - Checks if the translated text has "expanded" relative to the original.
   - Corresponding function: `translation_density_ratio(...)`

2. **Layout Density**
   - Checks if, with the current font size and line spacing, the content appears too cramped within the box.
   - Corresponding function: `layout_density_ratio(...)`

In [fit.py](../../../../../backend/pipeline/retainpdf_pipeline/render/layout/payload/fit.py), these two metrics are used together:

```python
length_density_ratio = translation_density_ratio(item, protected_text)
layout_density = layout_density_ratio(box, protected_text, font_size_pt=font_size_pt, line_step_pt=line_step)
is_dense_block = length_density_ratio >= COMPACT_TRIGGER_RATIO or layout_density >= LAYOUT_COMPACT_TRIGGER_RATIO
```

In other words, the system doesn't just ask, "Has the translation become longer?" or "Is the box almost full?" It asks both questions.

---

## II. First Layer: Has the Content Significantly Expanded?

A direct approach is to consider that if the original text consists of only a few words, but the translation becomes a long paragraph, it's likely more difficult to format.

This layer is handled by the `translation_density_ratio(...)` function in [text_common.py](../../../../../backend/pipeline/retainpdf_pipeline/render/layout/payload/text_common.py):

```python
def translation_density_ratio(item: dict, protected_text: str) -> float:
    source_words = source_word_count(item)
    if source_words <= 0:
        return 0.0
    zh_chars = translated_zh_char_count(protected_text)
    if zh_chars <= 0:
        return 0.0
    return zh_chars / source_words
```

This function performs a simple calculation:

- It counts the approximate number of English words in the original text: `source_word_count(item)`.
- It counts the number of Chinese characters in the translated text: `translated_zh_char_count(protected_text)`.
- It calculates the ratio "number of Chinese characters / number of original words".

The meaning is not to "precisely calculate formatting," but to quickly determine:

**Whether the translated text is visually more likely to become cramped compared to the original.**

### Example

Suppose an original text block has:

- Number of words: 20
- Number of Chinese characters in translation: 18

Then:

`translation_density_ratio = 18 / 20 = 0.9`

This indicates that it's already approaching a tight margin.

If another block has:

- Number of words: 20
- Number of Chinese characters in translation: 24

Then:

`translation_density_ratio = 24 / 20 = 1.2`

This block clearly "expanded" and should be treated more conservatively.

The current thresholds are also defined in the same file:

- `COMPACT_TRIGGER_RATIO = 0.9`
- `HEAVY_COMPACT_RATIO = 1.0`

In simpler terms:

- `>= 0.9`: Indicates that it's starting to become tight.
- `>= 1.0`: Indicates that it's already significantly compact.

---

## III. Second Layer: Will This Box Actually Be Filled with the Current Font Size?

The first layer only indicates whether "the content has become longer," but it doesn't consider the size of the box.

For the same ratio of `1.0`, two paragraphs:

- Placed in a wide 400pt body text box, might be perfectly fine.
- Placed in a narrow 160pt footnote box, might immediately overflow.

Therefore, the second layer must consider the "capacity" of the box.

This is handled by the `layout_density_ratio(...)` function in [text_common.py](../../../../../backend/pipeline/retainpdf_pipeline/render/layout/payload/text_common.py):

```python
def layout_density_ratio(
    inner: list[float],
    protected_text: str,
    *,
    font_size_pt: float,
    line_step_pt: float,
) -> float:
    width = max(8.0, inner[2] - inner[0])
    height = max(8.0, inner[3] - inner[1])
    zh_chars = translated_zh_char_count(protected_text)
    approx_char_width = max(font_size_pt * 0.92, 1.0)
    chars_per_line = max(4.0, width / approx_char_width)
    required_lines = max(1.0, zh_chars / chars_per_line)
    occupied_height = required_lines * line_step_pt
    return occupied_height / height
```

The logic of this function can be translated into plain language:

1. First, determine the width and height of the box.
2. Assume the approximate width of a single character at the current font size.
3. Estimate the number of characters that can fit on one line.
4. Estimate the number of lines the translated text will require.
5. Calculate the total height occupied by these lines.
6. Divide the occupied height by the box height.

The result is a very intuitive ratio:

- `< 1.0`: Theoretically, there's still enough space.
- `≈ 1.0`: It's already very tight.
- `> 1.0`: Theoretically, it's already overflowing.

### Example

Suppose a box has:

- Width: 180pt
- Height: 90pt
- Current font size: 9pt
- Current line spacing: 12pt
- Number of Chinese characters in translation: 72

A rough estimate:

- Approximate character width: `9 × 0.92 = 8.28pt`
- Approximately 21.7 characters can fit per line: `180 / 8.28 ≈ 21.7`
- Approximately 3.3 lines are required: `72 / 21.7 ≈ 3.3`
- Occupied height: `3.3 × 12 = 39.6pt`
- Layout density: `39.6 / 90 = 0.44`

This indicates that the block is not cramped.

If the same content is placed in another box:

- Width: 110pt
- Height: 48pt

Then:

- Approximately 13.3 characters can fit per line: `110 / 8.28 ≈ 13.3`
- Approximately 5.4 lines are required: `72 / 13.3 ≈ 5.4`
- Occupied height: `5.4 × 12 = 64.8pt`
- Layout density: `64.8 / 48 = 1.35`

This is a classic high-density block, and the current font size is likely too large.

---

## IV. Third Layer: How is the "True Capacity" of the Box Calculated?

The previous layer can only indicate whether "the content has become longer," but it doesn't consider the box itself.

For the same ratio of `1.0` for two paragraphs:

- Placed in a wide 400pt body text box, might be perfectly fine.
- Placed in a narrow 160pt footnote box, might immediately overflow.

Therefore, the second layer must consider the "capacity" of the box.

This is handled by the `layout_density_ratio(...)` function in [text_common.py](../../../../../backend/pipeline/retainpdf_pipeline/render/layout/payload/text_common.py):

```python
def layout_density_ratio(
    inner: list[float],
    protected_text: str,
    *,
    font_size_pt: float,
    line_step_pt: float,
) -> float:
    width = max(8.0, inner[2] - inner[0])
    height = max(8.0, inner[3] - inner[1])
    zh_chars = translated_zh_char_count(protected_text)
    approx_char_width = max(font_size_pt * 0.92, 1.0)
    chars_per_line = max(4.0, width / approx_char_width)
    required_lines = max(1.0, zh_chars / chars_per_line)
    occupied_height = required_lines * line_step_pt
    return occupied_height / height
```

The logic of this function can be translated into plain language:

1. First, determine the width and height of the box.
2. Assume the approximate width of a single character at the current font size.
3. Estimate the number of characters that can fit on one line.
4. Estimate the number of lines the translated text will require.
5. Calculate the total height occupied by these lines.
6. Divide the occupied height by the box height.

The result is a very intuitive ratio:

- `< 1.0`: Theoretically, there's still enough space.
- `≈ 1.0`: It's already very tight.
- `> 1.0`: Theoretically, it's already overflowing.

### Example

Suppose a box has:

- Width: 180pt
- Height: 90pt
- Current font size: 9pt
- Current line spacing: 12pt
- Number of Chinese characters in translation: 72

A rough estimate:

- Approximate character width: `9 × 0.92 = 8.28pt`
- Approximately 21.7 characters can fit per line: `180 / 8.28 ≈ 21.7`
- Approximately 3.3 lines are required: `72 / 21.7 ≈ 3.3`
- Occupied height: `3.3 × 12 = 39.6pt`
- Layout density: `39.6 / 90 = 0.44`

This indicates that the block is not cramped.

If the same content is placed in another box:

- Width: 110pt
- Height: 48pt

Then:

- Approximately 13.3 characters can fit per line: `110 / 8.28 ≈ 13.3`
- Approximately 5.4 lines are required: `72 / 13.3 ≈ 5.4`
- Occupied height: `5.4 × 12 = 64.8pt`
- Layout density: `64.8 / 48 = 1.35`

This is a classic high-density block, and the current font size is likely too large.

---

## V. Third Layer: How is the "True Capacity" of the Box Calculated?

The previous layer can only indicate whether "the content has become longer," but it doesn't consider the box itself.

For the same ratio of `1.0` for two paragraphs:

- Placed in a wide 400pt body text box, might be perfectly fine.
- Placed in a narrow 160pt footnote box, might immediately overflow.

Therefore, the second layer must consider the "capacity" of the box.

This is handled by the `layout_density_ratio(...)` function in [text_common.py](../../../../../backend/pipeline/retainpdf_pipeline/render/layout/payload/text_common.py):

```python
def layout_density_ratio(
    inner: list[float],
    protected_text: str,
    *,
    font_size_pt: float,
    line_step_pt: float,
) -> float:
    width = max(8.0, inner[2] - inner[0])
    height = max(8.0, inner[3] - inner[1])
    zh_chars = translated_zh_char_count(protected_text)
    approx_char_width = max(font_size_pt * 0.92, 1.0)
    chars_per_line = max(4.0, width / approx_char_width)
    required_lines = max(1.0, zh_chars / chars_per_line)
    occupied_height = required_lines * line_step_pt
    return occupied_height / height
```

The logic of this function can be translated into plain language:

1. First, determine the width and height of the box.
2. Assume the approximate width of a single character at the current font size.
3. Estimate the number of characters that can fit on one line.
4. Estimate the number of lines the translated text will require.
5. Calculate the total height occupied by these lines.
6. Divide the occupied height by the box height.

The result is a very intuitive ratio:

- `< 1.0`: Theoretically, there's still enough space.
- `≈ 1.0`: It's already very tight.
- `> 1.0`: Theoretically, it's already overflowing.

### Example

Suppose a box has:

- Width: 180pt
- Height: 90pt
- Current font size: 9pt
- Current line spacing: 12pt
- Number of Chinese characters in translation: 72

A rough estimate:

- Approximate character width: `9 × 0.92 = 8.28pt`
- Approximately 21.7 characters can fit per line: `180 / 8.28 ≈ 21.7`
- Approximately 3.3 lines are required: `72 / 21.7 ≈ 3.3`
- Occupied height: `3.3 × 12 = 39.6pt`
- Layout density: `39.6 / 90 = 0.44`

This indicates that the block is not cramped.

If the same content is placed in another box:

- Width: 110pt
- Height: 48pt

Then:

- Approximately 13.3 characters can fit per line: `110 / 8.28 ≈ 13.3`
- Approximately 5.4 lines are required: `72 / 13.3 ≈ 5.4`
- Occupied height: `5.4 × 12 = 64.8pt`
- Layout density: `64.8 / 48 = 1.35`

This is a classic high-density block, and the current font size is likely too large.

---

## V. Third Layer: How is the "True Capacity" of the Box Calculated?

The previous layer can only indicate whether "the content has become longer," but it doesn't consider the box itself.

For the same ratio of `1.0` for two paragraphs:

- Placed in a wide 400pt body text box, might be perfectly fine.
- Placed in a narrow 160pt footnote box, might immediately overflow.

Therefore, the second layer must consider the "capacity" of the box.

This is handled by the `layout_density_ratio(...)` function in [text_common.py](../../../../../backend/pipeline/retainpdf_pipeline/render/layout/payload/text_common.py):

```python
def layout_density_ratio(
    inner: list[float],
    protected_text: str,
    *,
    font_size_pt: float,
    line_step_pt: float,
) -> float:
    width = max(8.0, inner[2] - inner[0])
    height = max(8.0, inner[3] - inner[1])
    zh_chars = translated_zh_char_count(protected_text)
    approx_char_width = max(font_size_pt * 0.92, 1.0)
    chars_per_line = max(4.0, width / approx_char_width)
    required_lines = max(1.0, zh_chars / chars_per_line)
    occupied_height = required_lines * line_step_pt
    return occupied_height / height
```

The logic of this function can be translated into plain language:

1. First, determine the width and height of the box.
2. Assume the approximate width of a single character at the current font size.
3. Estimate the number of characters that can fit on one line.
4. Estimate the number of lines the translated text will require.
5. Calculate the total height occupied by these lines.
6. Divide the occupied height by the box height.

The result is a very intuitive ratio:

- `< 1.0`: Theoretically, there's still enough space.
- `≈ 1.0`: It's already very tight.
- `> 1.0`: Theoretically, it's already overflowing.

### Example

Suppose a box has:

- Width: 180pt
- Height: 90pt
- Current font size: 9pt
- Current line spacing: 12pt
- Number of Chinese characters in translation: 72

A rough estimate:

- Approximate character width: `9 × 0.92 = 8.28pt`
- Approximately 21.7 characters can fit per line: `180 / 8.28 ≈ 21.7`
- Approximately 3.3 lines are required: `72 / 21.7 ≈ 3.3`
- Occupied height: `3.3 × 12 = 39.6pt`
- Layout density: `39.6 / 90 = 0.44`

This indicates that the block is not cramped.

If the same content is placed in another box:

- Width: 110pt
- Height: 48pt

Then:

- Approximately 13.3 characters can fit per line: `110 / 8.28 ≈ 13.3`
- Approximately 5.4 lines are required: `72 / 13.3 ≈ 5.4`
- Occupied height: `5.4 × 12 = 64.8pt`
- Layout density: `64.8 / 48 = 1.35`

This is a classic high-density block, and the current font size is likely too large.

---

## V. Third Layer: How is the "True Capacity" of the Box Calculated?

The previous layer can only indicate whether "the content has become longer," but it doesn't consider the box itself.

For the same ratio of `1.0` for two paragraphs:

- Placed in a wide 400pt body text box, might be perfectly fine.
- Placed in a narrow 160pt footnote box, might immediately overflow.

Therefore, the second layer must consider the "capacity" of the box.

This is handled by the `layout_density_ratio(...)` function in [text_common.py](../../../../../backend/pipeline/retainpdf_pipeline/render/layout/payload/text_common.py):

```python
def layout_density_ratio(
    inner: list[float],
    protected_text: str,
    *,
    font_size_pt: float,
    line_step_pt: float,
) -> float:
    width = max(8.0, inner[2] - inner[0])
    height = max(8.0, inner[3] - inner[1])
    zh_chars = translated_zh_char_count(protected_text)
    approx_char_width = max(font_size_pt * 0.92, 1.0)
    chars_per_line = max(4.0, width / approx_char_width)
    required_lines = max(1.0, zh_chars / chars_per_line)
    occupied_height = required_lines * line_step_pt
    return occupied_height / height
```

The logic of this function can be translated into plain language:

1. First, determine the width and height of the box.
2. Assume the approximate width of a single character at the current font size.
3. Estimate the number of characters that can fit on one line.
4. Estimate the number of lines the translated text will require.
5. Calculate the total height occupied by these lines.
6. Divide the occupied height by the box height.

The result is a very intuitive ratio:

- `< 1.0`: Theoretically, there's still enough space.
- `≈ 1.0`: It's already very tight.
- `> 1.0`: Theoretically, it's already overflowing.

### Example

Suppose a box has:

- Width: 180pt
- Height: 90pt
- Current font size: 9pt
- Current line spacing: 12pt
- Number of Chinese characters in translation: 72

A rough estimate:

- Approximate character width: `9 × 0.92 = 8.28pt`
- Approximately 21.7 characters can fit per line: `180 / 8.28 ≈ 21.7`
- Approximately 3.3 lines are required: `72 / 21.7 ≈ 3.3`
- Occupied height: `3.3 × 12 = 39.6pt`
- Layout density: `39.6 / 90 = 0.44`

This indicates that the block is not cramped.

If the same content is placed in another box:

- Width: 110pt
- Height: 48pt

Then:

- Approximately 13.3 characters can fit per line: `110 / 8.28 ≈ 13.3`
- Approximately 5.4 lines are required: `72 / 13.3 ≈ 5.4`
- Occupied height: `5.4 × 12 = 64.8pt`
- Layout density: `64.8 / 48 = 1.35`

This is a classic high-density block, and the current font size is likely too large.

---

## V. Third Layer: How is the "True Capacity" of the Box Calculated?

The previous layer can only indicate whether "the content has become longer," but it doesn't consider the box itself.

For the same ratio of `1.0` for two paragraphs:

- Placed in a wide 400pt body text box, might be perfectly fine.
- Placed in a narrow 160pt footnote box, might immediately overflow.

Therefore, the second layer must consider the "capacity" of the box.

This is handled by the `layout_density_ratio(...)` function in [text_common.py](../../../../../backend/pipeline/retainpdf_pipeline/render/layout/payload/text_common.py):

```python
def layout_density_ratio(
    inner: list[float],
    protected_text: str,
    *,
    font_size_pt: float,
    line_step_pt: float,
) -> float:
    width = max(8.0, inner[2] - inner[0])
    height = max(8.0, inner[3] - inner[1])
    zh_chars = translated_zh_char_count(protected_text)
    approx_char_width = max(font_size_pt * 0.92, 1.0)
    chars_per_line = max(4.0, width / approx_char_width)
    required_lines = max(1.0, zh_chars / chars_per_line)
    occupied_height = required_lines * line_step_pt
    return occupied_height / height
```

The logic of this function can be translated into plain language:

1. First, determine the width and height of the box.
2. Assume the approximate width of a single character at the current font size.
3. Estimate the number of characters that can fit on one line.
4. Estimate the number of lines the translated text will require.
5. Calculate the total height occupied by these lines.
6. Divide the occupied height by the box height.

The result is a very intuitive ratio:

- `< 1.0`: Theoretically, there's still enough space.
- `≈ 1.0`: It's already very tight.
- `> 1.0`: Theoretically, it's already overflowing.

### Example

Suppose a box has:

- Width: 180pt
- Height: 90pt
- Current font size: 9pt
- Current line spacing: 12pt
- Number of Chinese characters in translation: 72

A rough estimate:

- Approximate character width: `9 × 0.92 = 8.28pt`
- Approximately 21.7 characters can fit per line: `180 / 8.28 ≈ 21.7`
- Approximately 3.3 lines are required: `72 / 21.7 ≈ 3.3`
- Occupied height: `3.3 × 12 = 39.6pt`
- Layout density: `39.6 / 90 = 0.44`

This indicates that the block is not cramped.

If the same content is placed in another box:

- Width: 110pt
- Height: 48pt

Then:

- Approximately 13.3 characters can fit per line: `110 / 8.28 ≈ 13.3`
- Approximately 5.4 lines are required: `72 / 13.3 ≈ 5.4`
- Occupied height: `5.4 × 12 = 64.8pt`
- Layout density: `64.8 / 48 = 1.35`

This is a classic high-density block, and the current font size is likely too large.

---

## V. Third Layer: How is the "True Capacity" of the Box Calculated?

The previous layer can only indicate whether "the content has become longer," but it doesn't consider the box itself.

For the same ratio of `1.0` for two paragraphs:

- Placed in a wide 400pt body text box, might be perfectly fine.
- Placed in a narrow 160