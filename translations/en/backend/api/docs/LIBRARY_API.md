> English translation of [backend/api/docs/LIBRARY_API.md](../../../../../backend/api/docs/LIBRARY_API.md). The Chinese original is authoritative.

# Library API Contract

The library's **external HTTP** API is documented in `docs/api` (the only official API documentation):

- [Books and Documents](../../../docs/api/13-书库/01-书与文档.md), [Collections, Tags, and Search](../../../docs/api/13-书库/02-合集标签与检索.md), [Metadata Recommendations](../../../docs/api/13-书库/03-元数据建议.md)

**Implementation Structure** (monolithic, not microservices):

```text
routes/library*.rs, collections.rs
  → `api.rs` within the `retainpdf-library` package (backend/packages/retainpdf-library/src)
      → Internal modules within the `retainpdf-library` package
```

Collaboration guidelines can be found in:

- [RUST_API_ARCHITECTURE.md](../RUST_API_ARCHITECTURE.md) §2.2–2.3
- [RUST_API_DIRECTORY_MAP.md](../RUST_API_DIRECTORY_MAP.md)
- [BOUNDARIES.md](../BOUNDARIES.md) (Library Facade)

This file is maintained for compatibility with existing links. Do not maintain a second set of API field descriptions here.