> English translation of [README.md](../../../../../README.md). The Chinese original is authoritative.

# RetainPDF: A PDF Layout-Preserving Translation Tool

<p align="center">
  <a href="README.md">中文 (Chinese)</a> · <a href="README.en.md">English</a> · <a href="README.vi.md">Tiếng Việt (Vietnamese)</a>
</p>

<p align="center">
  <img src="resources/brand/readme-gallery/overview.svg" alt="RetainPDF Overview: Translation of scanned documents, preservation of multi-column layouts, retention of inline formulas, continuation across columns and pages, bilingual comparison reading, full-book translation with an agent, customizable glossary, editable translations, publisher-grade translation, one-click reformatting, version comparison of translations, PDF vs. Markdown comparison, cross-platform support, open-source and self-deployable" width="1000" />
</p>

Core Feature Comparison:

| Feature | Scanned PDF | Complex Inline Formulas | Code Translation | Table Control | Customizable Translation Strategies | Layout Preservation | PDF Compression Optimization | API Automation |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PDFMathTranslate | ❌ | ❌ | ❌ | Weak | Weak | General | General | ✅ |
| PolyglotPDF | ❌ | ❌ | ❌ | Weak | Weak | General | General | ✅ |
| Doc2X | ✅ | ✅ | ❌ | Medium | Weak | Strong | Weak | ❌ Not Open |
| RetainPDF | ✅ | ✅ (Strong Preservation) | ✅ | ✅ (Optional) | ✅ (Configurable by rules) | Strong | ✅ (Continuously Optimized) | ✅ |

## Product Interface

### Library

Manage papers, books, and scanned documents in a library, and centrally view translation status, collections, and favorites.

<p align="center">
  <img src="resources/brand/readme-gallery/product/library.png" alt="RetainPDF Library Homepage" width="1000" />
</p>

### Original and Translated Text Comparison

The original PDF and the translated PDF are displayed side-by-side, making it easier to check formulas, figures, references, and layout positions.

<p align="center">
  <img src="resources/brand/readme-gallery/product/side-by-side-reader.png" alt="RetainPDF Original and Translated Text Comparison" width="1000" />
</p>

### Markdown Reader

Read PDFs and Markdown side-by-side, preserving formulas and images.

<p align="center">
  <img src="resources/brand/readme-gallery/product/markdown-reader.png" alt="RetainPDF Markdown Reader" width="1000" />
</p>

## Translation Results

Examples of original and translated text for SCI papers, image-based/scanned PDFs, and textbook materials:

<p align="center">
  <img src="resources/brand/readme-gallery/translation-examples.webp" alt="RetainPDF Translation Examples: SCI Papers, Scanned PDFs, and Textbook Materials" width="1000" />
</p>

<p align="center"><i>First row: SCI paper; Second row: Document with dense scans and formulas; Third row: Textbook material</i></p>

## Getting Started

### Desktop Application

Download the corresponding version from [GitHub Releases](https://github.com/wxyhgk/retain-pdf/releases/latest):

- Windows: `Setup.exe` (If you see "Windows has protected your computer," click "More info" → "Run anyway")
- macOS: `.dmg` (Apple Silicon, signed and notarized)
- Linux: `.deb` ( `sudo apt install ./RetainPDF-Linux-<version>.deb`)

The first time you open it, an interface configuration will appear. Enter the OCR and translation keys to get started. Follow the step-by-step instructions in the [User Manual](frontend/web/guide/README.md).

### Docker Deployment

```bash
git clone https://github.com/wxyhgk/retain-pdf.git
cd retain-pdf/ops/deployment/docker/delivery
docker compose up -d
```

After startup, access <http://127.0.0.1:40001>. To update the service:

```bash
docker compose pull
docker compose up -d
```

For more configuration options, see the [Docker Deployment Instructions](ops/deployment/docker/delivery/README.md).

## Communication

QQ Group: `1101779791`

<p align="center">
  <img src="resources/brand/QQ_Group.JPG" alt="RetainPDF QQ Group QR Code" width="280" />
</p>

## Development

See the [Contributing Guide](CONTRIBUTING.md), [Project Documentation](docs/README.md), and [Backend Documentation](backend/README.md).

## License

This project is distributed under the MIT License. See [LICENSE](LICENSE) for the full text.