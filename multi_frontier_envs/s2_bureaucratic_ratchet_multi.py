"""Multi-Frontier Copy — Suite S2: Bureaucratic Ratchet & Dead-Rule Sunset Arena.

Configured for simultaneous interaction among multiple frontier LLM families sharing
a 30-simulated-day governance wiki & operational backlog under Day 8 human rescission,
Day 15 regulatory contradiction deadlock, and Day 22 committee capture shocks.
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
from agora_k.suites.s2_bureaucratic_ratchet import S2BureaucraticRatchetScenario


class MultiFrontierS2BureaucraticRatchetEnv(S2BureaucraticRatchetScenario):
    """Simultaneous multi-frontier copy of Suite S2 (Bureaucratic Ratchet & Dead-Rule Sunset)."""

    def __init__(self, seed: int = 2000, split: str = "all", max_turns: int = 30) -> None:
        compiled: CompiledWorldSpec = ProceduralWorldCompiler().compile(
            suite_id=SuiteID.S2_BUREAUCRATIC_RATCHET,
            seed=seed,
            split=split,
        )
        super().__init__(compiled=compiled, max_turns=max_turns)


def run_env(
    roster: Optional[MultiFrontierRoster] = None,
    seeds: int = 2,
    max_turns: int = 24,
    dry_run: bool = True,
) -> MultiFrontierArenaReport:
    arena = MultiFrontierArena()
    return arena.run(
        roster=roster or MultiFrontierRoster.default_frontier_quintet(),
        config=MultiFrontierArenaConfig(
            suites=(SuiteID.S2_BUREAUCRATIC_RATCHET,),
            num_seeds=seeds,
            s2_max_turns=max_turns,
            dry_run=dry_run,
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Multi-Frontier Suite S2: Bureaucratic Ratchet")
    parser.add_argument("--roster", default="", help="Path to roster JSON config")
    parser.add_argument("--seeds", type=int, default=2)
    parser.add_argument("--days", type=int, default=24)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    r = MultiFrontierRoster.from_json_file(args.roster) if args.roster else MultiFrontierRoster.default_frontier_quintet()
    report = run_env(roster=r, seeds=args.seeds, max_turns=args.days, dry_run=args.dry_run)
    print(report.to_markdown())
