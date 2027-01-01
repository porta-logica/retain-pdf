"""Table Model（Translation of table T1）：OCR The table structure + Original text PDF Text layer → table.v1.

方案：docs/ops/planning/table-translation/. Table agent Define structure（G4）The initial draft and reconstruction are used in ``structure.py``.
"""
from .model import TABLE_MODEL_VERSION, build_table_model, content_kind, suggested_action
from .structure import TableStructure, table_structure

__all__ = [
    "TABLE_MODEL_VERSION",
    "TableStructure",
    "build_table_model",
    "content_kind",
    "suggested_action",
    "table_structure",
]
