> English translation of [backend/pipeline/retainpdf_pipeline/foundation/config/README.md](../../../../../../../backend/pipeline/retainpdf_pipeline/foundation/config/README.md). The Chinese original is authoritative.

# Configuration Layer Explanation

The `retainpdf_pipeline/foundation/config` directory is used for centralized configuration management, to avoid the shared layer from carrying all responsibilities.

## Decomposition Results

- Paths (`ROOT_DIR`, `DATA_DIR`, `OUTPUT_DIR`, and various cache directories) and task directory subdirectory names have been moved to the base package:
  `retainpdf_base.paths` and `retainpdf_base.output_layout` (in `backend/base`), shared by the pipeline and translation components.
- `fonts.py`:
  Contains only configuration related to fonts and font sizes, such as default font paths, default font sizes, and the default font family for Typst.
- `runtime.py`:
  Contains only runtime default settings, such as default page numbers, default output names, and PDF compression DPI.
- `layout.py`:
  Contains only configuration related to layout adjustments, as well as the `apply_layout_tuning(...)` function.
- `external_tools.py`:
  Specifies external programs that are not installed with the Python package (currently only Typst).

## How to Import

Import directly from the decomposed modules:

```python
from retainpdf_pipeline.foundation.config.fonts import DEFAULT_FONT_PATH
from retainpdf_pipeline.foundation.config.layout import apply_layout_tuning
```

Paths are obtained from the base package (`retainpdf_base.paths` and `retainpdf_base.output_layout`).