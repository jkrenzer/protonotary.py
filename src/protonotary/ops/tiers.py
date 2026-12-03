"""Authority tiers and the execution switch (0.1.0:D0054).

The agent front ends register only the tools a tier admits, and every call checks again here,
in the operation layer. The command line has no tiers: it runs at the highest tier with
execution allowed, so the check never refuses there.
"""

from enum import StrEnum

from ..errors import NotPermitted
from .table import Effect, Executes, Operation, operation


class Tier(StrEnum):
    """The authority a front end grants, lowest first."""

    READ = "read"
    PROPOSE = "propose"
    APPLY = "apply"
    ADMIN = "admin"


DEFAULT_TIER = Tier.PROPOSE
"""The MCP server's default tier (0.1.0:D0023)."""

ADMITS: dict[Tier, frozenset[Effect]] = {
    Tier.READ: frozenset({Effect.READ}),
    Tier.PROPOSE: frozenset({Effect.READ, Effect.STAGE}),
    Tier.APPLY: frozenset({Effect.READ, Effect.STAGE, Effect.WRITE}),
    Tier.ADMIN: frozenset(Effect),
}
"""The effect classes each tier admits."""


def admitted(op: Operation, tier: Tier) -> bool:
    """Whether `tier` admits the operation `op`."""
    return op.effect in ADMITS[tier]


def lowest_tier(op: Operation) -> Tier:
    """The lowest tier that admits `op`."""
    return next(t for t in Tier if admitted(op, t))


def check_permitted(
    name: str,
    *,
    tier: Tier = Tier.ADMIN,
    allow_exec: bool = True,
    executing: bool = False,
) -> None:
    """Refuse a call of the operation `name` outside `tier`, or one that would run the
    configured linter (`executing`) without the execution switch, with `NotPermitted` naming
    the `serve` option that would admit it. The defaults are the command line's: highest tier,
    execution allowed."""
    op = operation(name)
    if not admitted(op, tier):
        needed = lowest_tier(op)
        raise NotPermitted(
            f"{op.name} needs the authority tier {needed} or higher; this server runs at "
            f"tier {tier}. Start `protonotary serve --tier {needed}` to allow it"
        )
    if executing and op.executes is Executes.LINTER and not allow_exec:
        raise NotPermitted(
            f"{op.name} runs the configured linter, an external process, which this server "
            "does not allow. Start `protonotary serve --allow-exec` to allow it"
        )
