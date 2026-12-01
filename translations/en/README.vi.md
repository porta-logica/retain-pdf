> English translation of [README.vi.md](../../../../../README.vi.md). The Chinese original is authoritative.

# RetainPDF: PDF Translation Tool that Preserves Layout

<p align="center">
  <a href="README.md">中文 (Chinese)</a> · <a href="README.en.md">English</a> · <a href="README.vi.md">Tiếng Việt (Vietnamese)</a>
</p>

<p align="center">
  <img src="resources/brand/RetainPDF-github.svg" alt="RetainPDF" width="320" />
</p>

RetainPDF is currently the only open-source project that translates image-based and scanned PDFs while preserving the original layout, achieving translation quality and text alignment comparable to, or even exceeding, commercial counterparts.

Its self-developed layout algorithm effectively restores complex formulas and multi-column article structures. It supports scanned PDF translation, PDF structure optimization, source code protection, custom translation strategies, and an open API.

The translation system is also developed in-house, with special handling for content spanning multiple columns or pages, sentence breaks, and continuous paragraphs. It reconstructs complete semantic units before translation, rather than translating individual OCR frames in isolation, which preserves context.

You can also choose to use the "Agent" mode: it reads the entire book beforehand to standardize terminology and writing style, and then translates each page, reviewing each paragraph to ensure consistency in terminology throughout the book. This is ideal for books that require careful reading.

**RetainPDF's superior in-line formula preservation is a key advantage: formulas, surrounding text, and in-line layout are maintained after translation – something that other open-source PDF translation projects currently cannot achieve.**

The source code, API, and deployment methods are all completely open, supporting self-deployment and open-source extensions.

Comparison of core capabilities:

| Project          | Scanned PDFs | Complex In-line Formulas | No Source Code Errors | Table Control | Custom Translation Strategies | Layout Preservation | PDF Size Optimization | API Automation |
|-----------------|--------------|-------------------------|------------------------|---------------|-----------------------------|---------------------|-----------------------|----------------|
| PDFMathTranslate | ❌           | ❌                      | ❌                     | Limited      | Limited                    | Medium              | Medium                | ✅             |
| PolyglotPDF     | ❌           | ❌                      | ❌                     | Limited      | Limited                    | Medium              | Medium                | ✅             |
| Doc2X           | ✅           | ✅                      | ❌                     | Good         | Limited                    | Good                | Limited              | ❌ (Not Public) |
| RetainPDF       | ✅           | ✅ (Superior Preservation) | ✅                     | ✅ (Optional) | ✅ (Rule-Based)              | Good                | ✅ (Continuously Improving) | ✅             |

## Product Features

### Library

Manage articles, books, and scanned documents in a single library; track translation status, collections, and favorites.

<p align="center">
  <img src="resources/brand/readme-gallery/product/library.png" alt="RetainPDF Document Library" width="1000" />
</p>

### Side-by-Side Reader

Display the original PDF and the translated version side-by-side for comparison of formulas, images, citations, and layout.

<p align="center">
  <img src="resources/brand/readme-gallery/product/side-by-side-reader.png" alt="Side-by-Side PDF Reader in RetainPDF" width="1000" />
</p>

### Markdown Reader

Read PDFs and Markdown side-by-side while preserving formulas and images.

<p align="center">
  <img src="resources/brand/readme-gallery/product/markdown-reader.png" alt="RetainPDF Markdown Reader" width="1000" />
</p>

## Translation Examples

Comparison of original and translated versions for scientific articles, scanned PDFs, documents with many formulas, and books:

<p align="center">
  <img src="resources/brand/readme-gallery/translation-examples.webp" alt="RetainPDF Translation Examples for Articles, Scanned PDFs, and Books" width="1000" />
</p>

<p align="center"><sub style="font-size: smaller;">Row 1: Scientific Article · Row 2: Scanned Document with Many Formulas · Row 3: Book and Textbook</sub style="font-size: smaller;"></p>

## Getting Started

### Desktop Application

Download the appropriate package from [GitHub Releases](https://github.com/wxyhgk/retain-pdf/releases/latest):

- Windows: `Setup.exe` (If you see "Windows has protected your computer," click "More info" → "Run anyway")
- macOS: `.dmg` (Apple chip, signed and notarized)
- Linux: `.deb` (`sudo apt install ./RetainPDF-Linux-<version>.deb`)

The first time you open the application, it will prompt you for OCR and translation keys. Follow the step-by-step instructions in the [user guide (Chinese)](frontend/web/guide/README.md).

### Docker

```bash
git clone https://github.com/wxyhgk/retain-pdf.git
cd retain-pdf/ops/deployment/docker/delivery
docker compose up -d
```

After startup, open <http://127.0.0.1:40001>. To update:

```bash
docker compose pull
docker compose up -d
```

See the [Docker deployment guide](ops/deployment/docker/delivery/README.md) for more options.

## Community

QQ Group: `1101779791`

<p align="center">
  <img src="resources/brand/QQ_Group.JPG" alt="RetainPDF QQ Group QR Code" width="280" />
</p>

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md), [project documentation](docs/README.md), and [backend guide](backend/README.md).

## License

This project is licensed under the MIT License. See the full license at [LICENSE](LICENSE).