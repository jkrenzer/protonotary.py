"""The operation layer (0.1.0:D0055): one function per operation, its descriptor table
(0.1.0:D0047) and the authority check (0.1.0:D0054).

The command line, its structured mode and the agent tools are front ends over these functions:
they read input, call an operation, and print, serialise or return its result model
(`protonotary.results`). Provisional until 0.1.0.
"""

from .core import (
    EXECUTION_NOT_ALLOWED,
    NO_LINTER_SET,
    SchemaTarget,
    build,
    build_report,
    doctor,
    explain,
    hash_records,
    interrupted,
    lint_files,
    lint_record,
    providers,
    recover,
    render,
    schema,
)
from .proposals import (
    apply,
    discard_proposal,
    list_proposals,
    pending_messages,
    propose_build,
    propose_delete,
    propose_record,
    show_proposal,
)
from .table import (
    BY_NAME,
    OPERATIONS,
    Effect,
    Executes,
    Operation,
    Stability,
    operation,
)
from .tiers import (
    ADMITS,
    DEFAULT_TIER,
    Tier,
    admitted,
    check_permitted,
    lowest_tier,
)

__all__ = [
    "ADMITS",
    "BY_NAME",
    "DEFAULT_TIER",
    "EXECUTION_NOT_ALLOWED",
    "NO_LINTER_SET",
    "OPERATIONS",
    "Effect",
    "Executes",
    "Operation",
    "SchemaTarget",
    "Stability",
    "Tier",
    "admitted",
    "apply",
    "build",
    "build_report",
    "check_permitted",
    "discard_proposal",
    "doctor",
    "explain",
    "hash_records",
    "interrupted",
    "lint_files",
    "lint_record",
    "list_proposals",
    "lowest_tier",
    "operation",
    "pending_messages",
    "propose_build",
    "propose_delete",
    "propose_record",
    "providers",
    "recover",
    "render",
    "schema",
    "show_proposal",
]
