> English translation of [README.en.md](../../../../../README.en.md). The Chinese original is authoritative.

# RetainPDF: Layout-Preserving PDF Translation

<p align="center">
  <a href="README.md">中文</a> · <a href="README.en.md">English</a> · <a href="README.vi.md">Tiếng Việt</a>
</p>

<p align="center">
  <img src="resources/brand/RetainPDF-github.svg" alt="RetainPDF" width="320" />
</p>

RetainPDF is currently the only open-source project designed for layout-preserving translation of image-based and scanned PDFs, offering translation and typesetting quality that matches or even surpasses comparable commercial products.

It features an in-house typography algorithm that restores complex formulas and multi-column layouts. It also includes scanned PDF translation, PDF structure optimization, code protection, custom translation strategies, and an open API.

The translation system is also built in-house, with dedicated handling for cross-column and cross-page passages, broken sentences, and continued paragraphs. It restores complete semantic units before translation, rather than translating isolated OCR boxes and losing context.

You can also choose Agent translation: it reads the entire book first to standardize terms and style, then translates page by page and reviews each paragraph, ensuring that each term has a consistent translation throughout the book. This is ideal for books you will read closely.

**RetainPDF's defining advantage lies in its ability to handle inline formulas: formulas, surrounding text, and inline layout remain stable after translation—a capability that other open-source PDF translators currently lack.**

The code, API, and deployment stack are fully open, with support for self-hosting and further development.

Core capability comparison:

| Project | Scanned PDFs | Complex inline formulas | Protect code from translation | Table control | Custom translation strategy | Layout preservation | PDF size optimization | API automation |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PDFMathTranslate | ❌ | ❌ | ❌ | Limited | Limited | Average | Average | ✅ |
| PolyglotPDF | ❌ | ❌ | ❌ | Limited | Limited | Average | Average | ✅ |
| Doc2X | ✅ | ✅ | ❌ | Moderate | Limited | Strong | Limited | ❌ Not public |
| RetainPDF | ✅ | ✅ Strong preservation | ✅ | ✅ Optional | ✅ Rule-based | Strong | ✅ Continuously improved | ✅ |

## Product

### Library

Manage papers, books, and scanned documents in a single library, with features for tracking translation status, creating collections, and marking favorites.

<p align="center">
  <img src="resources/brand/readme-gallery/product/library.png" alt="RetainPDF document library" width="1000" />
</p>

### Side-by-side reading

Compare the source and translated PDFs side by side on the same page to verify formulas, figures, citations, and layout.

<p align="center">
  <img src="resources/brand/readme-gallery/product/side-by-side-reader.png" alt="RetainPDF side-by-side source and translation reader" width="1000" />
</p>

### Markdown reading

Read PDF and Markdown files side by side while preserving formulas and images.

<p align="center">
  <img src="resources/brand/readme-gallery/product/markdown-reader.png" alt="RetainPDF Markdown reader" width="1000" />
</p>

## Translation examples

Examples of source-to-translation for scientific papers, scanned PDFs, documents with complex formulas, and books:

<p align="center">
  <img src="resources/brand/readme-gallery/translation-examples.webp" alt="RetainPDF translation examples for papers, scanned PDFs, and books" width="1000" />
</p>

<p align="center"><substyle>Row 1: scientific papers · Row 2: scanned and formula-heavy documents · Row 3: books and textbooks</substyle></p>

## Quick start

### Desktop

Download the appropriate package from [GitHub Releases](https://github.com/wxyhgk/retain-pdf/releases/latest):

- Windows: `Setup.exe` (on “Windows protected your PC”, click “More info” → “Run anyway”)
- macOS: `.dmg` (Apple silicon, signed and notarized)
- Linux: `.deb` (`sudo apt install ./RetainPDF-Linux-<version>.deb`)

On first launch, the app will prompt you for your OCR and translation keys.  For step-by-step instructions, see the [user guide (Chinese)](frontend/web/guide/README.md).

### Docker

```bash
git clone https://github.com/wxyhgk/retain-pdf.git
cd retain-pdf/ops/deployment/docker/delivery
docker compose up -d
```

Open <http://127.0.0.1:40001>. To update:

```bash
docker compose pull
docker compose up -d
```

See the [Docker deployment guide](ops/deployment/docker/delivery/README.md) for more options.

## Community

QQ group: `1101779791`

<p align="center">
  <img src="resources/brand/QQ_Group.JPG" alt="RetainPDF QQ group QR code" width="280" />
</p>

## Development

See the [contribution guide](CONTRIBUTING.md), [project documentation](docs/README.md), and [backend guide](backend/README.md).

## License

This project is distributed under the MIT License. See [LICENSE](LICENSE) for the full text.