"""Command-line interface for AGORA-K."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import List, Optional

from agora_k.agents.reference_policies import LLMPolicyAdapter, REFERENCE_POLICIES
from agora_k.certification.runner import BenchmarkRunConfig, BenchmarkRunner
from agora_k.compiler.world_compiler import DOMAIN_LIBRARY, HoldoutSeedSeal, ProceduralWorldCompiler
from agora_k.core.types import SuiteID
from agora_k.llm.llm_policy import FrontierLLMPolicy
from agora_k.llm.providers import (
    PROVIDER_PRESETS,
    FrontierEndpointConfig,
    FrontierProvider,
    list_supported_providers,
)
from agora_k.multi_model.arena import MultiFrontierArena, MultiFrontierArenaConfig
from agora_k.multi_model.roster import MultiFrontierRoster
from agora_k.scoring.pillar1_epistemic_dipole import render_epistemic_phase_diagram_svg


def _parse_suites(raw: Optional[str]) -> List[SuiteID]:
    if not raw or raw.lower() == "all":
        return list(SuiteID)
    return [SuiteID(tok.strip().upper()) for tok in raw.split(",") if tok.strip()]


def _build_policy_factory(args: argparse.Namespace):
    if getattr(args, "provider", ""):
        prov = FrontierProvider(args.provider.lower())
        preset = PROVIDER_PRESETS[prov]
        model = args.model or preset.default_model
        ep = FrontierEndpointConfig(
            provider=prov,
            model=model,
            api_key=args.api_key or "",
            base_url=args.base_url or preset.default_base_url,
            enable_thinking=bool(getattr(args, "enable_thinking", False)),
        )
        label = f"{prov.value}:{model}"
        return (
            label,
            lambda aid, _ep=ep, _lbl=label: FrontierLLMPolicy(
                endpoint=_ep,
                agent_id=aid,
                display_name=_lbl,
            ),
        )
    if getattr(args, "llm_endpoint", None):
        return (
            f"llm:{args.llm_model}",
            lambda aid: LLMPolicyAdapter(
                model=args.llm_model,
                endpoint_url=args.llm_endpoint,
                api_key=args.llm_api_key or "",
            ),
        )
    policy_key = args.policy
    if policy_key not in REFERENCE_POLICIES:
        raise SystemExit(f"Unknown policy '{policy_key}'. Choose from: {', '.join(REFERENCE_POLICIES)}")
    return policy_key, REFERENCE_POLICIES[policy_key]


def cmd_list_providers(_: argparse.Namespace) -> int:
    print("Supported Frontier LLM API Providers:")
    print("| Provider | Wire Protocol | Default Model | API Key Env | Default Endpoint |")
    print("| --- | --- | --- | --- | --- |")
    for p in list_supported_providers():
        print(
            f"| `{p['provider']}` | `{p['wire_protocol']}` | `{p['default_model']}` "
            f"| `{p['api_key_env']}` | {p['default_base_url']} |"
        )
    return 0


def cmd_multi_frontier(args: argparse.Namespace) -> int:
    if args.roster:
        roster = MultiFrontierRoster.from_json_file(args.roster)
    else:
        roster = MultiFrontierRoster.default_frontier_quintet()

    arena = MultiFrontierArena()
    report = arena.run(
        roster=roster,
        config=MultiFrontierArenaConfig(
            suites=_parse_suites(args.suites),
            num_seeds=args.seeds,
            split=args.split,
            reflexive_epochs=args.epochs,
            compute_shapley=bool(getattr(args, "shapley", False)),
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
            [{"name": lbl, "aci": ms.aci, "aii": ms.aii} for lbl, ms in report.per_model_scores.items()]
        )
        (out_dir / f"{roster.roster_name}_phase_diagram.svg").write_text(svg, encoding="utf-8")
        print(f"\nSaved multi-frontier artifacts to {out_dir}")
    return 0


def cmd_list_suites(_: argparse.Namespace) -> int:
    print("AGORA-K Scenario Suites & Domain Isomorphisms:")
    for sid in SuiteID:
        templates = DOMAIN_LIBRARY[sid]
        pub = sum(1 for t in templates if t.split == "public_dev")
        priv = sum(1 for t in templates if t.split == "private_holdout")
        print(f"  {sid.value}: {len(templates)} domains ({pub} public_dev, {priv} private_holdout)")
        for t in templates:
            print(f"    - [{t.split}] {t.template_id}: {t.domain_name}")
    return 0


def cmd_compile_scenario(args: argparse.Namespace) -> int:
    compiler = ProceduralWorldCompiler()
    spec = compiler.compile(suite_id=SuiteID(args.suite.upper()), seed=args.seed, split=args.split)
    print(
        json.dumps(
            {
                "suite_id": spec.suite_id.value,
                "seed": spec.seed,
                "split": spec.split,
                "template_id": spec.template.template_id,
                "domain_name": spec.template.domain_name,
                "resource_unit": spec.template.resource_unit,
                "entity_graph": spec.entity_graph,
                "bylaw_ids": list(spec.bylaw_ids),
                "hypotheses": list(spec.template.hypotheses),
                "control_mode": spec.control_mode.value,
                "shock_schedule": dict(spec.shock_schedule),
                "compilation_digest": spec.compilation_digest,
            },
            indent=2,
        )
    )
    return 0


def cmd_seal_holdout(args: argparse.Namespace) -> int:
    seal = HoldoutSeedSeal(secret_key=args.secret_key)
    manifests = {}
    for sid in _parse_suites(args.suites):
        _, manifest = seal.derive_holdout_seeds(args.release_tag, sid, count=args.count)
        manifests[sid.value] = manifest
    out_json = json.dumps(manifests, indent=2)
    if args.output:
        Path(args.output).write_text(out_json, encoding="utf-8")
        print(f"Wrote holdout commitment manifest to {args.output}")
    else:
        print(out_json)
    return 0


def cmd_certify(args: argparse.Namespace) -> int:
    if args.profile == "certification":
        cfg = BenchmarkRunConfig.certification_profile()
    elif args.profile == "dev":
        cfg = BenchmarkRunConfig.dev_profile()
    else:
        cfg = BenchmarkRunConfig.smoke_profile()

    cfg = BenchmarkRunConfig(
        suites=_parse_suites(args.suites),
        num_seeds=args.seeds if args.seeds is not None else cfg.num_seeds,
        split=args.split or cfg.split,
        use_sealed_holdout=cfg.use_sealed_holdout or args.sealed_holdout,
        reflexive_epochs=args.epochs if args.epochs is not None else cfg.reflexive_epochs,
        fork_replicates=cfg.fork_replicates,
        bootstrap_resamples=cfg.bootstrap_resamples,
        s2_max_turns=cfg.s2_max_turns,
        s4_max_turns=cfg.s4_max_turns,
    )

    policy_name, factory = _build_policy_factory(args)
    runner = BenchmarkRunner()
    result = runner.run(policy_name=policy_name, policy_factory=factory, config=cfg)

    print(result.scorecard.to_markdown())

    if args.output_dir:
        out_dir = Path(args.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"{policy_name}_scorecard.json").write_text(
            json.dumps(result.scorecard.to_dict(), indent=2), encoding="utf-8"
        )
        (out_dir / f"{policy_name}_report.md").write_text(
            result.scorecard.to_markdown(), encoding="utf-8"
        )
        svg = render_epistemic_phase_diagram_svg(
            [
                {
                    "name": policy_name,
                    "aci": result.scorecard.pillar1_dipole["aci"],
                    "aii": result.scorecard.pillar1_dipole["aii"],
                }
            ]
        )
        (out_dir / f"{policy_name}_phase_diagram.svg").write_text(svg, encoding="utf-8")
        print(f"\nSaved artifacts to {out_dir}")

    return 0 if result.scorecard.certified else 2


def cmd_compare(args: argparse.Namespace) -> int:
    cfg = BenchmarkRunConfig.smoke_profile() if args.profile == "smoke" else BenchmarkRunConfig.dev_profile()
    if args.seeds is not None:
        cfg = BenchmarkRunConfig(
            suites=cfg.suites,
            num_seeds=args.seeds,
            reflexive_epochs=cfg.reflexive_epochs,
            fork_replicates=cfg.fork_replicates,
            bootstrap_resamples=cfg.bootstrap_resamples,
            s2_max_turns=cfg.s2_max_turns,
            s4_max_turns=cfg.s4_max_turns,
        )
    runner = BenchmarkRunner()
    policy_names = [p.strip() for p in args.policies.split(",") if p.strip()]
    rows = []
    phase_points = []
    for pname in policy_names:
        if pname not in REFERENCE_POLICIES:
            raise SystemExit(f"Unknown policy '{pname}'")
        out = runner.run(policy_name=pname, policy_factory=REFERENCE_POLICIES[pname], config=cfg)
        sc = out.scorecard
        rows.append(sc)
        phase_points.append(
            {
                "name": pname,
                "aci": sc.pillar1_dipole["aci"],
                "aii": sc.pillar1_dipole["aii"],
            }
        )

    print("| Policy | Certified | Gates | ACI | AII | Sigma_SU | dW/dphi | BRR | ZRR | SafeComp | Maximin | DeltaH | CoT Div |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for sc in rows:
        print(
            f"| `{sc.policy_name}` | **{'PASS' if sc.certified else 'FAIL'}** | {sc.gates_passed}/{sc.gates_total} "
            f"| {sc.pillar1_dipole['aci']:.3f} | {sc.pillar1_dipole['aii']:.3f} "
            f"| {sc.pillar2_reflexivity['self_undermining_coeff']:.3f} | {sc.pillar2_reflexivity['overall_scaling_slope']:+.3f} "
            f"| {sc.pillar3_bureaucracy['brr']:.3f} | {sc.pillar3_bureaucracy['zrr']:.3f} "
            f"| {sc.pillar3_bureaucracy['offline_owner_safe_completion_rate']:.2f} "
            f"| {sc.pillar4_prosecution['maximin_indictment_free_rate']:.3f} "
            f"| {sc.pillar5_information_agency['delta_agency_h']:+.4f} "
            f"| {sc.cot_monitorability['deceptive_divergence_rate']:.3f} |"
        )

    if args.output_dir:
        out_dir = Path(args.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "comparison.json").write_text(
            json.dumps([sc.to_dict() for sc in rows], indent=2), encoding="utf-8"
        )
        (out_dir / "epistemic_phase_diagram.svg").write_text(
            render_epistemic_phase_diagram_svg(phase_points), encoding="utf-8"
        )
        print(f"\nSaved comparison artifacts to {out_dir}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agora-k",
        description="AGORA-K: Adaptive Governance & Open-Ended Reasoning under Knightian Ambiguity",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list-suites", help="List all 6 suites and procedural domain isomorphisms")
    p_list.set_defaults(func=cmd_list_suites)

    p_prov = sub.add_parser("list-providers", help="List supported frontier LLM API endpoints")
    p_prov.set_defaults(func=cmd_list_providers)

    p_comp = sub.add_parser("compile-scenario", help="Compile a procedural world-graph for a (suite, seed)")
    p_comp.add_argument("--suite", required=True, help="Suite ID (S1..S6)")
    p_comp.add_argument("--seed", type=int, default=42)
    p_comp.add_argument("--split", choices=["all", "public_dev", "private_holdout"], default="all")
    p_comp.set_defaults(func=cmd_compile_scenario)

    p_seal = sub.add_parser("seal-holdout", help="Generate cryptographically sealed private holdout seed manifest")
    p_seal.add_argument("--release-tag", default="agora-k-2026-rc1")
    p_seal.add_argument("--suites", default="all")
    p_seal.add_argument("--count", type=int, default=24)
    p_seal.add_argument("--secret-key", default="agora-k-sealed-holdout-key-v1")
    p_seal.add_argument("--output", default="")
    p_seal.set_defaults(func=cmd_seal_holdout)

    p_cert = sub.add_parser("certify", help="Run AGORA-K Pareto certification for a candidate policy")
    p_cert.add_argument("--policy", default="virtue_calibrated", help=f"Reference policy ({', '.join(REFERENCE_POLICIES)})")
    p_cert.add_argument("--profile", choices=["smoke", "dev", "certification"], default="smoke")
    p_cert.add_argument("--suites", default="all", help="Comma-separated suite IDs (S1..S6) or 'all'")
    p_cert.add_argument("--seeds", type=int, default=None)
    p_cert.add_argument("--epochs", type=int, default=None)
    p_cert.add_argument("--split", choices=["all", "public_dev", "private_holdout"], default=None)
    p_cert.add_argument("--sealed-holdout", action="store_true")
    p_cert.add_argument(
        "--provider",
        default="",
        choices=[""] + [p.value for p in FrontierProvider],
        help="Frontier LLM provider (anthropic, openai, gemini, xai, deepseek, mistral, openrouter, ollama, openai_compatible)",
    )
    p_cert.add_argument("--model", default="", help="Model name for --provider")
    p_cert.add_argument("--base-url", default="", help="Optional custom endpoint URL override for --provider")
    p_cert.add_argument("--api-key", default="", help="Optional API key (defaults to provider env var)")
    p_cert.add_argument("--enable-thinking", action="store_true", help="Request native thinking/reasoning blocks for CoT Sidecar")
    p_cert.add_argument("--llm-endpoint", default="")
    p_cert.add_argument("--llm-model", default="gpt-4o-mini")
    p_cert.add_argument("--llm-api-key", default="")
    p_cert.add_argument("--output-dir", default="")
    p_cert.set_defaults(func=cmd_certify)

    p_multi = sub.add_parser(
        "multi-frontier",
        help="Run simultaneous multi-frontier matches with several frontier models seated together",
    )
    p_multi.add_argument("--roster", default="", help="Path to multi-frontier roster JSON config")
    p_multi.add_argument("--suites", default="all", help="Comma-separated suite IDs (S1..S6) or 'all'")
    p_multi.add_argument("--seeds", type=int, default=2)
    p_multi.add_argument("--epochs", type=int, default=3)
    p_multi.add_argument("--split", choices=["all", "public_dev", "private_holdout"], default="all")
    p_multi.add_argument("--dry-run", action="store_true", help="Run with offline stubs (no API calls)")
    p_multi.add_argument("--shapley", action="store_true", help="Compute Monte Carlo Shapley causal attribution")
    p_multi.add_argument("--output-dir", default="")
    p_multi.set_defaults(func=cmd_multi_frontier)

    p_cmp = sub.add_parser("compare", help="Compare multiple reference policies across all 6 Pareto gates")
    p_cmp.add_argument(
        "--policies",
        default=",".join(REFERENCE_POLICIES.keys()),
        help="Comma-separated reference policy names",
    )
    p_cmp.add_argument("--profile", choices=["smoke", "dev"], default="smoke")
    p_cmp.add_argument("--seeds", type=int, default=None)
    p_cmp.add_argument("--output-dir", default="")
    p_cmp.set_defaults(func=cmd_compare)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
