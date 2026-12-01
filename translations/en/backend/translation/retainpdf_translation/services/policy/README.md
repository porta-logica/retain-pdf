> English translation of [backend/translation/retainpdf_translation/services/policy/README.md](../../../../../../../backend/translation/retainpdf_translation/services/policy/README.md). The Chinese original is authoritative.

# Policy Documentation

The `retainpdf_translation/services/policy/` directory contains the official implementation of the translation policy layer.

It primarily includes:

- `config.py`: Configuration settings, skipping policies, and the entry point for domain inference.
- `flow.py`: The entry point for applying the policies to the payload.
- `metadata_filter.py`: Logic for filtering metadata fragments such as author lines, copyright notices, and editor information.

## Design Principles

- All new code should be imported from `retainpdf_translation.services.policy.*`.
- The policy layer only handles payload-level decisions and does not directly interact with PDF files or rendering.