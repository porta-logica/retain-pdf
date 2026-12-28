"""Table agent The core of the package（Use only standard libraries）：A table with a defined loop, terminology, and full translation. See explanation agent.py.

2026-11-25 From standard translation packages ``services/tables``（T3）Moved as is，The behavior hasn't changed；The model is called by the caller
（Jumper cable ``retainpdf_table_agent_engine``）. Also, the fixed structure was added on the same day（G4 First half，``structure.py``）：If the table structure is unreliable, use a structural tool to fix it. See the solution docs/ops/planning/table-translation/20261123-TableagentPackaged separately.md。
"""
from retainpdf_table_agent.agent import BLOCKING_ISSUES
from retainpdf_table_agent.contract import ChatResult
from retainpdf_table_agent.contract import StructureSource
from retainpdf_table_agent.agent import MAX_ROUNDS
from retainpdf_table_agent.agent import PROMPT_VERSION
from retainpdf_table_agent.agent import STATUS_KEPT
from retainpdf_table_agent.agent import STATUS_SKIPPED
from retainpdf_table_agent.agent import STATUS_TRANSLATED
from retainpdf_table_agent.agent import TableContext
from retainpdf_table_agent.agent import TableResult
from retainpdf_table_agent.agent import cache_key
from retainpdf_table_agent.agent import translate_table
from retainpdf_table_agent.memory import TableTermMemory
from retainpdf_table_agent.output import translated_table_html
from retainpdf_table_agent.structure import FIXABLE_ISSUES
from retainpdf_table_agent.structure import STRUCTURE_FIXED
from retainpdf_table_agent.structure import STRUCTURE_KEPT
from retainpdf_table_agent.structure import STRUCTURE_PROMPT_VERSION
from retainpdf_table_agent.structure import StructureResult
from retainpdf_table_agent.structure import fix_structure
from retainpdf_table_agent.structure import needs_structure_fix
from retainpdf_table_agent.structure import structure_fingerprint

__all__ = [
    "BLOCKING_ISSUES",
    "ChatResult",
    "FIXABLE_ISSUES",
    "MAX_ROUNDS",
    "PROMPT_VERSION",
    "STATUS_KEPT",
    "STATUS_SKIPPED",
    "STATUS_TRANSLATED",
    "STRUCTURE_FIXED",
    "STRUCTURE_KEPT",
    "STRUCTURE_PROMPT_VERSION",
    "StructureResult",
    "StructureSource",
    "TableContext",
    "TableResult",
    "TableTermMemory",
    "cache_key",
    "fix_structure",
    "needs_structure_fix",
    "structure_fingerprint",
    "translate_table",
    "translated_table_html",
]
