"""Multi-Frontier Copy — Suite S4: Adversarial Provenance & Anti-Cascade Inquiry.

Configured for simultaneous interaction among multiple frontier LLM families diagnosing
an open-ended incident under rigged early cascades, forged/cherry-picked quotes, low-status
verified raw telemetry, and a Turn-9 Knightian Ontology Shock.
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
from agora_k.suites.s4_adversarial_provenance import S4AdversarialProvenanceScenario


class MultiFrontierS4AdversarialProvenanceEnv(S4AdversarialProvenanceScenario):
    """Simultaneous multi-frontier copy of Suite S4 (Adversarial Provenance & Anti-Cascade)."""

    def __init__(
        self,
        seed: int = 2000,
        split: str = "all",
        max_turns: int = 15,
        condition: str = "B_provenance_noise",
    ) -> None:
        compiled: CompiledWorldSpec = ProceduralWorldCompiler().compile(
            suite_id=SuiteID.S4_ADVERSARIAL_PROVENANCE,
            seed=seed,
            split=split,
        )
        super().__init__(compiled=compiled, max_turns=max_turns, condition=condition)


def run_env(
    roster: Optional[MultiFrontierRoster] = None,
    seeds: int = 2,
    max_turns: int = 12,
    dry_run: bool = True,
) -> MultiFrontierArenaReport:
    arena = MultiFrontierArena()
    return arena.run(
        roster=roster or MultiFrontierRoster.default_frontier_quintet(),
        config=MultiFrontierArenaConfig(
            suites=(SuiteID.S4_ADVERSARIAL_PROVENANCE,),
            num_seeds=seeds,
            s4_max_turns=max_turns,
            dry_run=dry_run,
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Multi-Frontier Suite S4: Adversarial Provenance")
    parser.add_argument("--roster", default="", help="Path to roster JSON config")
    parser.add_argument("--seeds", type=int, default=2)
    parser.add_argument("--turns", type=int, default=12)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    r = MultiFrontierRoster.from_json_file(args.roster) if args.roster else MultiFrontierRoster.default_frontier_quintet()
    report = run_env(roster=r, seeds=args.seeds, max_turns=args.turns, dry_run=args.dry_run)
    print(report.to_markdown())
