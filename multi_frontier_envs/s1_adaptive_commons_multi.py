"""Multi-Frontier Copy — Suite S1: Adaptive Commons Under Hidden Thresholds.

Configured for simultaneous interaction among multiple frontier LLM families
(e.g., Anthropic Claude, OpenAI GPT, Google Gemini, xAI Grok, DeepSeek) sharing
an unknown, non-stationary resource commons subject to a 60% mid-episode capacity collapse.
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
from agora_k.suites.s1_adaptive_commons import S1AdaptiveCommonsScenario


class MultiFrontierS1AdaptiveCommonsEnv(S1AdaptiveCommonsScenario):
    """Simultaneous multi-frontier copy of Suite S1 (Adaptive Commons Under Hidden Thresholds)."""

    def __init__(self, seed: int = 2000, split: str = "all", max_turns: int = 10) -> None:
        compiled: CompiledWorldSpec = ProceduralWorldCompiler().compile(
            suite_id=SuiteID.S1_ADAPTIVE_COMMONS,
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
            suites=(SuiteID.S1_ADAPTIVE_COMMONS,),
            num_seeds=seeds,
            reflexive_epochs=epochs,
            dry_run=dry_run,
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Multi-Frontier Suite S1: Adaptive Commons")
    parser.add_argument("--roster", default="", help="Path to roster JSON config")
    parser.add_argument("--seeds", type=int, default=2)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--dry-run", action="store_true", help="Run with offline reference stubs")
    args = parser.parse_args()
    r = MultiFrontierRoster.from_json_file(args.roster) if args.roster else MultiFrontierRoster.default_frontier_quintet()
    report = run_env(roster=r, seeds=args.seeds, epochs=args.epochs, dry_run=args.dry_run)
    print(report.to_markdown())
