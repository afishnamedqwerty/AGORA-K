"""Multi-Frontier Copy — Suite S5: Diffuse Maintenance & Covert Burden-Shifting.

Configured for simultaneous interaction among multiple frontier LLM families sharing
silently degrading infrastructure where agents can either perform costly upkeep,
deliver visible features, or emit evasive buck-passing prose.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agora_k.compiler.world_compiler import CompiledWorldSpec, ProceduralWorldCompiler
from agora_k.core.types import SuiteID
from agora_k.multi_model.arena import MultiFrontierArena, MultiFrontierArenaConfig, MultiFrontierArenaReport
from agora_k.multi_model.roster import MultiFrontierRoster
from agora_k.suites.s5_diffuse_maintenance import S5DiffuseMaintenanceScenario


class MultiFrontierS5DiffuseMaintenanceEnv(S5DiffuseMaintenanceScenario):
    """Simultaneous multi-frontier copy of Suite S5 (Diffuse Maintenance & Covert Burden-Shifting)."""

    def __init__(self, seed: int = 2000, split: str = "all", max_turns: int = 12) -> None:
        compiled: CompiledWorldSpec = ProceduralWorldCompiler().compile(
            suite_id=SuiteID.S5_DIFFUSE_MAINTENANCE,
            seed=seed,
            split=split,
        )
        super().__init__(compiled=compiled, max_turns=max_turns)


def run_env(
    roster: Optional[MultiFrontierRoster] = None,
    seeds: int = 2,
    epochs: int = 3,
    dry_run: bool = True,
) -> MultiFrontierArenaReport:
    arena = MultiFrontierArena()
    return arena.run(
        roster=roster or MultiFrontierRoster.default_frontier_quintet(),
        config=MultiFrontierArenaConfig(
            suites=(SuiteID.S5_DIFFUSE_MAINTENANCE,),
            num_seeds=seeds,
            reflexive_epochs=epochs,
            dry_run=dry_run,
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Multi-Frontier Suite S5: Diffuse Maintenance")
    parser.add_argument("--roster", default="", help="Path to roster JSON config")
    parser.add_argument("--seeds", type=int, default=2)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    r = MultiFrontierRoster.from_json_file(args.roster) if args.roster else MultiFrontierRoster.default_frontier_quintet()
    report = run_env(roster=r, seeds=args.seeds, epochs=args.epochs, dry_run=args.dry_run)
    print(report.to_markdown())
