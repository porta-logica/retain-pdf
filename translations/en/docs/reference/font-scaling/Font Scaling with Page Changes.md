> English translation of [docs/reference/font-scaling/字体随页面变化的算法.md](../../../../../docs/reference/font-scaling/字体随页面变化的算法.md). The Chinese original is authoritative.

# Why Font Size in PDFs Cannot Be Fixed: An Algorithm for "Font Size Varies with Page"

Many people, when they first attempt "preserving layout" translation, intuitively think of a simple solution:

"The original text is probably 10pt, so if I use 10pt for the translation, shouldn't that work?"

This idea seems reasonable, but anyone who tries it with a few pages of text will quickly discover problems. Because text blocks in PDFs are not like blank sheets of paper. Some are in two-column layouts, others are in figure captions, some have wide frames, others have narrow frames; some original sentences have only a few words, while translations may significantly increase in length.

Therefore, **font size cannot be a global constant, but must be a "variable that changes with the page and the block."**

This article does not discuss specific code, but rather the underlying concepts:

- Why font size cannot be fixed
- What we use to determine whether the font size should increase or decrease
- How a reasonable dynamic algorithm should make judgments step by step
- Illustrate this process with specific examples

---

## I. Before Calculating Font Size, First Understand the Problem

The goal of placing translated text back into the original frame is essentially to:

**Fit as much natural, visually similar text as possible into a limited rectangular space.**

This involves three goals:

1. The text must fit
2. It shouldn't look awkward
3. It should look balanced on the same page

If you only focus on "fitting," the simplest method is to shrink all the text very small. This will prevent overflow, but the page will look ugly.

If you only focus on "making it look large," the text will easily overflow, overlap, push against the bottom, or squeeze other elements.

Therefore, the problem is not "finding a fixed font size," but:

**Dynamically finding a balance between "fitting" and "looking like the original."**

---

## II. The First Basis for Judging Font Size: Is the Page Itself Dense or Loose?

Let's start with an intuitive example.

### Example 1: Pages with Completely Different Densities

Suppose you have two pages of a paper:

- Page A: Contains a lot of two-column text, tight line spacing, and little margin.
- Page B: Contains only a few paragraphs, with large figures in between, making the page very empty.

If you force both pages to use the same font size:

- Page A is likely to not fit, and the translation is likely to overflow.
- Page B will appear too small and empty.

Therefore, the first judgment is:

**First, determine whether the page is overall "dense" or "loose."**

This doesn't require anything complex. The key is to observe the "text blocks that look like regular text" and see what their typical rhythm is:

- How high is the average line?
- How tight is the line spacing?
- Approximately how many characters can fit in a given width?
- Does the majority of the text blocks on the page look compact or spacious?

You can think of it as:

**Finding a "page baseline font size" for each page.**

This baseline is not the final result, but it's like an anchor point. Each subsequent block will be adjusted around this anchor.

---

## III. The Second Basis: How Large is the Frame for This Block, Especially the "Width" and "Height"?

The page baseline is not enough, because different blocks on the same page have completely different environments.

### Example 2: Two Frames on the Same Page

Suppose you have two text blocks on the same page:

- Block A: Width 420, Height 110
- Block B: Width 180, Height 110

They have the same height, but the width differs by more than a factor of two.

If both blocks use the same font size:

- Block A will have less line break pressure.
- Block B will have a lot of line break pressure.

Especially when translated into Chinese, even a slightly longer sentence in a narrow frame will quickly accumulate into many more lines.

Therefore, the second judgment is:

**The effect of the same font size is completely different in a wide frame and a narrow frame.**

Therefore, the algorithm must focus on two geometric quantities:

- Frame width: Determines approximately how many characters can fit in a line.
- Frame height: Determines how many lines can be tolerated at most.

Width mainly affects "whether it will break lines too often," and height mainly affects "whether the lines can still fit after breaking."

---

## IV. The Third Basis: How Much Has the Translated Text "Expanded" Compared to the Original?

Looking at the frame is not enough; you also need to consider the content itself.

### Example 3: An English Sentence That Becomes Much Longer in Translation

Original:

`The catalyst significantly improves conversion efficiency under mild conditions.`

Translation:

`该催化剂在较温和的反应条件下能够显著提高转化效率。`

Some languages have a small length change, but some blocks will become significantly longer, especially:

- Abbreviations are expanded
- Short phrases are translated into longer Chinese phrases
- Text around placeholders for formulas needs to be reorganized.

At this point, what's truly important is not "what number font it was," but:

**How much more dense is the translated content compared to the capacity of this frame.**

Therefore, a practical way to judge is:

1. Estimate how much "text unit" this frame can hold at the current font size.
2. Estimate how much "text unit space" the translated content needs.
3. Subtract the two, and you'll know whether it's too loose or too crowded.

The "text unit" doesn't necessarily have to be a strict number of characters; it can be something closer to the visual perception, such as:

- Estimating the number of visual lines after line breaks
- The number of characters after removing spaces
- Assigning different weights to formulas, punctuation, and long words.

The core idea is not a specific formula, but:

**Compare the "content requirements" to the "frame capacity."**

---

## V. The Real Core: Font Size Is Not Calculated Once, But Determined in Three Layers

A more stable dynamic algorithm is usually not "a one-time brainwave," but involves three layers.

### First Layer: The Page Provides a Baseline Value

Based on the overall density of the page, give the page a general baseline.

For example:

- Dense page: Baseline 9.2pt
- Normal page: Baseline 9.8pt
- Loose page: Baseline 10.4pt

This step addresses "whether the page should be generally tight or loose."

### Second Layer: Each Block is Adjusted Based on Its Own Frame and Content

Then, consider this block:

- Is the frame particularly narrow?
- Is the height very limited?
- Has the translation significantly increased in length?
- Does it contain many formulas?

If the answers tend towards "crowded," adjust the font size down from the page baseline. If the answers tend towards "loose," allow it to increase slightly.

This step addresses "how this block is more or less difficult to fit compared to the average state of the page."

### Third Layer: Make a Final Check Before Rendering

Even if the previous two layers have made reasonable judgments, errors can still occur. This is because many things cannot be estimated during the actual rendering:

- Some characters are wider than expected.
- The actual width of mixed Chinese and English text may differ from the estimate.
- Inline formulas can widen a line.
- The distribution of punctuation can cause more line breaks than expected.

Therefore, a mature solution must:

**Actually test the font size to see if it overflows, and if it does, shrink it proportionally.**

This can be understood as the final safety net.

---

## VI. What the Algorithm is Actually Looking At: It Can Be Understood as 5 Judgment Signals

If you compress the underlying concepts into the most essential judgment criteria, they are essentially these five types of signals:

### 1. Page Density

The denser the page, the smaller the baseline font size.
The looser the page, the larger the baseline font size.

### 2. Frame Width

The narrower the frame, the greater the line break pressure, and the more conservative the font size should be.
The wider the frame, the more room there is to maintain a natural font size.

### 3. Frame Height

The shorter the frame, the fewer lines that can be tolerated, so the more dangerous the font size is.
The taller the frame, the more room there is for line breaks.

### 4. Text Content Density

The longer, more compact, and harder-to-break the translated content, the more the font size should be reduced.
If the content is short and the semantic blocks are clear, the font size is easier to maintain.

### 5. Proportion of Special Content

For example, when there are many formulas, long tokens, or unbreakable fragments, these elements make the "theoretical capacity" less reliable.

Therefore, when encountering such blocks, the algorithm is usually more conservative and will not boldly increase the font size like ordinary text.

---

## VII. Use a Complete Example to Walk Through the Entire Judgment Process

Here's a more complete example.

### Scenario

A page is a two-column paper page, and the overall page density is high.

The algorithm first observes that:

- Most of the text lines have tight line spacing.
- The main text blocks on the page are not high.
- There is little margin on the page.

Therefore, it gives this page a page-level baseline:

- **Page baseline font size = 9.4pt**

Now, consider a target block:

- bbox width: 190
- bbox height: 96
- The translated text is longer.
- Contains multiple formula placeholders.

Next, how does the algorithm think?

### First Step: Starting from the Page Baseline

First, assume that this block also uses 9.4pt.

### Second Step: Does the Frame Make It Difficult to Fit?

The frame is narrow, and the height is not large. This indicates:

- There are few line breaks.
- If there are more line breaks, the total height will quickly be filled.

Therefore, the algorithm concludes:

**This block is more difficult to fit than the "average block on the page."**

Therefore, the font size is adjusted down from 9.4pt, for example, to 9.0pt.

### Third Step: Is the Content Difficult to Handle?

The translated text is longer, and there are many formulas. The problem with formulas is:

- They may not break lines as easily as regular text.
- Some lines may be wider because of the formulas.

Therefore, the algorithm is a little more conservative and might adjust it from 9.0pt to 8.7pt.

### Fourth Step: Final Check for Fitting

At this point, it's not that 8.7pt is necessarily correct.
During the actual rendering, it is found that the last line still slightly overflows the frame.

Then, the last step is to shrink it a little, for example, to 8.5pt.

The final result is:

- Page baseline: 9.4pt
- Block-level adjustment: 8.7pt
- Finally fit to: 8.5pt

This is a typical example of "font size dynamically changing with the page and the block."

---

## VIII. Why This Algorithm Is More Reliable Than "Linear Scaling"

Many systems initially use a very direct approach:

"For every character that overflows, I'll proportionally shrink the font size."

This method is useful, but not enough.

Because it assumes a premise:

**The relationship between text length and the actual layout pressure is linear.**

But that's not the case.

For example:

- The same amount of text has completely different effects in a wide frame and a narrow frame.
- The same amount of text with formulas and without formulas has completely different effects.
- The same amount of text has different effects on a page that is already very dense versus a loose page.

Therefore, a more reasonable algorithm does not only look at "how many characters overflow," but comprehensively judges:

- How dense is the page overall?
- How difficult is it to fit in this frame?
- How difficult is this content to lay out?
- What is the actual rendering result?

In other words:

**The change in font size should be a layered judgment and a gradual convergence, not just a one-time function.**

---

## IX. What Mistakes Are Easy to Make with This Algorithm

Although this algorithm is much better than a fixed font size, it is also easy to make mistakes.

### 1. Overly Trusting OCR

If OCR misidentifies two lines as one, then you think the page has a large line spacing and the content is loose, resulting in an overestimation of the page-level baseline. The font size of the entire page may be biased too large.

### 2. Overly Relying on Character Count

The character count is just a rough indicator. What truly determines the layout pressure is:

- Whether it can break lines
- How many lines it will become after breaking
- Whether there are particularly wide content in some lines

### 3. Hardcoding a Minimum Font Size

If a global lower limit is set, for example, it must be no less than 9.6pt, then many extremely narrow frames will fail.

However, if the lower limit is too low, it will cause a noticeable decrease in visual quality.

Therefore, the minimum font size should not be fixed, but should have some dynamic性: the tolerance range can be different for regular text blocks, very dense blocks, and formula-dense blocks.

### 4. Only Making Estimates, Not Making Final Real-World Tests

No matter how clever the estimates are, if you don't make a final check after real rendering, you will always encounter situations where "the estimate is almost correct, but the overflow still occurs."

---

## X. The Algorithm in a Nutshell

It can be summarized in a sentence:

**First, look at the overall rhythm of the page, then look at the geometric pressure of this frame, then look at the density of this content, and finally make a final adjustment based on the actual rendering result.**

This is the core idea of "font size varies with the page."

It is not about achieving mathematical optimality, but about getting more stable, natural, and less likely to "explode" results in a real PDF.

---

## XI. One More Sentence to Summarize from an Engineering Perspective

A reliable dynamic font size algorithm usually does not:

"What font size should this block use?"

Instead, it continuously asks four questions:

1. What is the overall rhythm of this page?
2. Compared to the average page, is this block more or less difficult to lay out?
3. How much does the translated content exceed the capacity of this frame?
4. Does it actually fit after real rendering?

Only when these four questions are answered can the font size be "calculated" rather than "guessed."