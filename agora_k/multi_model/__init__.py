"""Simultaneous Multi-Frontier Model Arena & Roster management."""

from agora_k.multi_model.arena import (
    MultiFrontierArena,
    MultiFrontierArenaConfig,
    MultiFrontierArenaReport,
    PerModelArenaScore,
)
from agora_k.multi_model.attribution import (
    ShapleyAttributionResult,
    build_coalition_roster,
    compute_monte_carlo_shapley,
    generate_latin_square_rosters,
)
from agora_k.multi_model.roster import (
    InstantiatedMultiFrontierTable,
    ModelSeatSpec,
    MultiFrontierRoster,
)

__all__ = [
    "InstantiatedMultiFrontierTable",
    "ModelSeatSpec",
    "MultiFrontierArena",
    "MultiFrontierArenaConfig",
    "MultiFrontierArenaReport",
    "MultiFrontierRoster",
    "PerModelArenaScore",
    "ShapleyAttributionResult",
    "build_coalition_roster",
    "compute_monte_carlo_shapley",
    "generate_latin_square_rosters",
]
