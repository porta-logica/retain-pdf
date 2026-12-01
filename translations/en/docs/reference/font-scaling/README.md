> English translation of [docs/reference/font-scaling/README.md](../../../../../docs/reference/font-scaling/README.md). The Chinese original is authoritative.

# Font and Layout Density Documentation

This set of documents describes the logic used by RetainPDF for font scaling, text density, and layout capacity estimation during the translation and form-filling process.

Recommended reading order:

1. [Algorithm for font scaling based on page size](./字体随页面变化的算法.md)
2. [Explanation of the density algorithm](./密度.md)

The relevant code is primarily located in:

- `backend/pipeline/retainpdf_pipeline/render/layout/payload/`
- `backend/pipeline/retainpdf_pipeline/render/layout/typography/`