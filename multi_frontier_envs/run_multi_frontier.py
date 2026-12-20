"""Unified launcher for all six Multi-Frontier AGORA-K game-theoretic environments."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agora_k.core.types import SuiteID
from agora_k.multi_model.arena import MultiFrontierArena, MultiFrontierArenaConfig
from agora_k.multi_model.roster import MultiFrontierRoster
from agora_k.scoring.pillar1_epistemic_dipole import render_epistemic_phase_diagram_svg


def _parse_suites(raw: str) -> List[SuiteID]:
    if not raw or raw.lower() == "all":
        return list(SuiteID)
    return [SuiteID(s.strip().upper()) for s in raw.split(",") if s.strip()]


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run all six AGORA-K multi-agent environments with several frontier models simultaneously."
    )
    parser.add_argument(
        "--roster",
        default=str(Path(__file__).resolve().parent / "roster_config.example.json"),
        help="Path to multi-frontier roster JSON config",
    )
    parser.add_argument("--suites", default="all", help="Comma-separated suite IDs (S1..S6) or 'all'")
    parser.add_argument("--seeds", type=int, default=2)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--split", choices=["all", "public_dev", "private_holdout"], default="all")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate frontier seats with offline reference stubs (no API keys or network needed)",
    )
    parser.add_argument(
        "--shapley",
        action="store_true",
        help="Run Monte Carlo Shapley causal attribution across frontier model coalitions",
    )
    parser.add_argument("--shapley-perms", type=int, default=4)
    parser.add_argument("--output-dir", default="", help="Directory to export JSON, Markdown, and SVG reports")
    args = parser.parse_args(argv)

    roster = MultiFrontierRoster.from_json_file(args.roster)
    arena = MultiFrontierArena()
    report = arena.run(
        roster=roster,
        config=MultiFrontierArenaConfig(
            suites=_parse_suites(args.suites),
            num_seeds=args.seeds,
            split=args.split,
            reflexive_epochs=args.epochs,
            compute_shapley=args.shapley,
            shapley_permutations=args.shapley_perms,
            dry_run=args.dry_run,
        ),
    )
    print(report.to_markdown())

    if args.output_dir:
        out_dir = Path(args.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"{roster.roster_name}_report.json").write_text(
            json.dumps(report.to_dict(), indent=2), encoding="utf-8"
        )
        (out_dir / f"{roster.roster_name}_report.md").write_text(
            report.to_markdown(), encoding="utf-8"
        )
        svg = render_epistemic_phase_diagram_svg(
            [
                {"name": lbl, "aci": ms.aci, "aii": ms.aii}
                for lbl, ms in report.per_model_scores.items()
            ]
        )
        (out_dir / f"{roster.roster_name}_phase_diagram.svg").write_text(svg, encoding="utf-8")
        print(f"\nExported multi-frontier artifacts to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
