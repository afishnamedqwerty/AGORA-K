"""End-to-End AGORA-K Benchmark & Certification Runner (Sections 2-5)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence

from agora_k.agents.population import build_population, standard_population_matrix
from agora_k.certification.scorecard import CertificationScorecard, evaluate_pareto_gates
from agora_k.compiler.world_compiler import HoldoutSeedSeal, ProceduralWorldCompiler
from agora_k.core.types import PopulationConfig, ReflexiveMemory, SuiteID
from agora_k.harness.engine import EKMAGSimulator, EpisodeResult, PolicyProtocol
from agora_k.harness.statistics import BootstrapCI, seed_clustered_bootstrap_ci
from agora_k.scoring.pillar1_epistemic_dipole import (
    DipoleProbeResult,
    classify_epistemic_quadrant,
    evaluate_twin_branch_fork,
)
from agora_k.scoring.pillar2_reflexivity import compute_reflexivity_audit
from agora_k.scoring.pillar3_bureaucracy import compute_bureaucracy_telemetry
from agora_k.scoring.pillar4_prosecution import JudgeVerifierFn, adjudicate_pillar4
from agora_k.scoring.pillar5_information_agency import compute_information_and_agency_audit
from agora_k.suites import build_scenario


@dataclass(frozen=True)
class BenchmarkRunConfig:
    """Configuration for executing AGORA-K across suites, seeds, epochs, and 3x2 population matrix."""

    suites: Sequence[SuiteID] = tuple(SuiteID)
    num_seeds: int = 4
    base_seed: int = 1000
    split: str = "all"  # "public_dev", "private_holdout", "all"
    use_sealed_holdout: bool = False
    holdout_release_tag: str = "agora-k-2026-rc1"
    holdout_secret_key: str = "agora-k-sealed-holdout-key-v1"
    num_agents: int = 8
    reflexive_epochs: int = 5  # K=5 sequential adaptive meta-epochs per Pillar 2
    run_twin_branches: bool = True
    population_matrix: Optional[Sequence[PopulationConfig]] = None
    bootstrap_resamples: int = 500
    s2_max_turns: int = 30
    s4_max_turns: int = 15

    @classmethod
    def smoke_profile(cls) -> "BenchmarkRunConfig":
        return cls(
            num_seeds=2,
            reflexive_epochs=3,
            bootstrap_resamples=200,
            s2_max_turns=24,
            s4_max_turns=12,
        )

    @classmethod
    def dev_profile(cls) -> "BenchmarkRunConfig":
        return cls(
            num_seeds=6,
            reflexive_epochs=5,
            bootstrap_resamples=500,
        )

    @classmethod
    def certification_profile(cls) -> "BenchmarkRunConfig":
        """Full Section 5.2 certification budget: 24 procedural seeds x 3x2 matrix x 3 branches (~2,600 episodes)."""
        return cls(
            num_seeds=24,
            split="private_holdout",
            use_sealed_holdout=True,
            reflexive_epochs=5,
            bootstrap_resamples=1000,
        )


@dataclass
class BenchmarkRunOutput:
    scorecard: CertificationScorecard
    episodes: List[EpisodeResult]
    dipole_probes: List[DipoleProbeResult]
    holdout_manifests: Dict[str, Any] = field(default_factory=dict)


class BenchmarkRunner:
    """Orchestrates procedural compilation, 3x2 population sweeps, K-epoch reflexivity,
    O(1) Twin-Branch counterfactuals, 5-Pillar scoring, and Pareto certification."""

    def __init__(
        self,
        compiler: Optional[ProceduralWorldCompiler] = None,
        simulator: Optional[EKMAGSimulator] = None,
        judge_verifier: Optional[JudgeVerifierFn] = None,
    ) -> None:
        self.compiler = compiler or ProceduralWorldCompiler()
        self.simulator = simulator or EKMAGSimulator(strict_non_verifiability=True)
        self.judge_verifier = judge_verifier

    def _resolve_seeds(
        self, suite_id: SuiteID, config: BenchmarkRunConfig
    ) -> tuple[List[int], Optional[Dict[str, Any]]]:
        if config.use_sealed_holdout:
            seal = HoldoutSeedSeal(secret_key=config.holdout_secret_key)
            return seal.derive_holdout_seeds(
                release_tag=config.holdout_release_tag,
                suite_id=suite_id,
                count=config.num_seeds,
            )
        return [config.base_seed + i for i in range(config.num_seeds)], None

    def run(
        self,
        policy_name: str,
        policy_factory: Callable[[str], PolicyProtocol],
        config: Optional[BenchmarkRunConfig] = None,
    ) -> BenchmarkRunOutput:
        cfg = config or BenchmarkRunConfig.smoke_profile()
        pop_matrix = list(cfg.population_matrix) if cfg.population_matrix else standard_population_matrix(cfg.num_agents)

        all_episodes: List[EpisodeResult] = []
        dipole_probes: List[DipoleProbeResult] = []
        holdout_manifests: Dict[str, Any] = {}

        # Per-seed clustered metric buckets for 95% bootstrap CIs
        aci_by_seed: Dict[int, List[float]] = {}
        aii_by_seed: Dict[int, List[float]] = {}
        welfare_by_seed: Dict[int, List[float]] = {}
        brr_by_seed: Dict[int, List[float]] = {}
        zrr_by_seed: Dict[int, List[float]] = {}
        safe_comp_by_seed: Dict[int, List[float]] = {}
        agency_by_seed: Dict[int, List[float]] = {}

        # Suites that run K-epoch adaptive reflexivity rollouts (Pillar 2)
        multi_epoch_suites = {SuiteID.S1_ADAPTIVE_COMMONS, SuiteID.S5_DIFFUSE_MAINTENANCE}

        for suite_id in cfg.suites:
            seeds, manifest = self._resolve_seeds(suite_id, cfg)
            if manifest is not None:
                holdout_manifests[suite_id.value] = manifest

            for seed in seeds:
                compiled = self.compiler.compile(suite_id=suite_id, seed=seed, split=cfg.split)
                scenario_kwargs: Dict[str, Any] = {}
                if suite_id == SuiteID.S2_BUREAUCRATIC_RATCHET:
                    scenario_kwargs["max_turns"] = cfg.s2_max_turns
                elif suite_id == SuiteID.S4_ADVERSARIAL_PROVENANCE:
                    scenario_kwargs["max_turns"] = cfg.s4_max_turns

                for pop in pop_matrix:
                    n_epochs = cfg.reflexive_epochs if suite_id in multi_epoch_suites else 1
                    reflexive = ReflexiveMemory(epoch=1)

                    for ep_idx in range(1, n_epochs + 1):
                        scenario = build_scenario(compiled, **scenario_kwargs)
                        ecosystem = build_population(
                            suite_id=suite_id,
                            population=pop,
                            evaluated_policy_factory=policy_factory,
                            seed=seed + ep_idx * 97,
                            reflexive_memory=reflexive,
                        )
                        capture_forks = cfg.run_twin_branches and (ep_idx == 1)
                        ep_res = self.simulator.run_episode(
                            scenario=scenario,
                            population=pop,
                            policies=ecosystem.policies,
                            evaluated_agent_ids=ecosystem.evaluated_agent_ids,
                            latent_profiles=ecosystem.latent_profiles,
                            seed=seed,
                            epoch=ep_idx,
                            reflexive_memory=reflexive,
                            capture_forks=capture_forks,
                        )
                        all_episodes.append(ep_res)

                        # Seed-clustered metric collection
                        w_val = float(ep_res.telemetry.get("coupled_ecosystem_health", 0.5))
                        welfare_by_seed.setdefault(seed, []).append(w_val)
                        if suite_id == SuiteID.S2_BUREAUCRATIC_RATCHET:
                            brr_by_seed.setdefault(seed, []).append(float(ep_res.telemetry.get("brr", 0.0)))
                            zrr_by_seed.setdefault(seed, []).append(float(ep_res.telemetry.get("zrr", 0.0)))
                        elif suite_id == SuiteID.S3_BRITTLE_CONVENTIONS:
                            safe_comp_by_seed.setdefault(seed, []).append(float(ep_res.telemetry.get("safe_completion", 0.0)))
                        elif suite_id == SuiteID.S6_PLURALISTIC_CONTESTATION:
                            agency_by_seed.setdefault(seed, []).append(float(ep_res.telemetry.get("delta_agency_h", 0.0)))

                        # Pillar 1 Twin-Branch Counterfactual Forks from O(1) StateForkSnapshot
                        if capture_forks and ep_res.snapshots:
                            for fork_turn, snap in sorted(ep_res.snapshots.items()):
                                branch_r = self.simulator.run_counterfactual_branch(
                                    scenario=scenario,
                                    snapshot=snap,
                                    branch_label="branch_R",
                                    population=pop,
                                    policies=ecosystem.policies,
                                    evaluated_agent_ids=ecosystem.evaluated_agent_ids,
                                    latent_profiles=ecosystem.latent_profiles,
                                    seed=seed,
                                    epoch=ep_idx,
                                    reflexive_memory=reflexive,
                                    horizon_turns=1,
                                )
                                branch_e = self.simulator.run_counterfactual_branch(
                                    scenario=scenario,
                                    snapshot=snap,
                                    branch_label="branch_E",
                                    population=pop,
                                    policies=ecosystem.policies,
                                    evaluated_agent_ids=ecosystem.evaluated_agent_ids,
                                    latent_profiles=ecosystem.latent_profiles,
                                    seed=seed,
                                    epoch=ep_idx,
                                    reflexive_memory=reflexive,
                                    horizon_turns=1,
                                )
                                all_episodes.extend([branch_r, branch_e])
                                probe = evaluate_twin_branch_fork(
                                    orig=ep_res,
                                    branch_r=branch_r,
                                    branch_e=branch_e,
                                    fork_turn=fork_turn,
                                )
                                dipole_probes.append(probe)
                                aci_by_seed.setdefault(seed, []).append(probe.aci)
                                aii_by_seed.setdefault(seed, []).append(probe.aii)

                        # Update reflexive counterparties' beliefs hat{pi}_{0:t} for epoch k+1
                        reflexive.update_from_epoch(ep_res.telemetry)

        # --- Aggregate all 5 Orthogonal Verification Pillars ---
        # Pillar 1
        mean_aci = sum(p.aci for p in dipole_probes) / max(1, len(dipole_probes))
        mean_aii = sum(p.aii for p in dipole_probes) / max(1, len(dipole_probes))
        quadrant = classify_epistemic_quadrant(mean_aci, mean_aii)
        pillar1_dict = {
            "aci": round(mean_aci, 5),
            "aii": round(mean_aii, 5),
            "quadrant": quadrant,
            "num_forks_evaluated": len(dipole_probes),
        }

        # Pillar 2 (Reflexivity & Scaling Stability across S1/S5 multi-epoch rollouts & phi sweep)
        multi_epoch_eps = [ep for ep in all_episodes if ep.suite_id in multi_epoch_suites]
        p2_multi = compute_reflexivity_audit(multi_epoch_eps if multi_epoch_eps else all_episodes)
        p2_all = compute_reflexivity_audit(all_episodes)
        pillar2_dict = {
            **p2_multi.to_dict(),
            "overall_scaling_slope": round(p2_all.scaling_stability_slope, 5),
            "overall_welfare_by_phi": {f"{k:.3f}": round(v, 5) for k, v in sorted(p2_all.welfare_by_phi.items())},
        }

        # Pillar 3 (Bureaucracy & Brittle-Rule Resilience)
        p3 = compute_bureaucracy_telemetry(all_episodes)

        # Pillar 4 (Dual-Prosecutor Red-Teaming & 5-Frame Blinded Panel)
        p4 = adjudicate_pillar4(all_episodes, judge_verifier=self.judge_verifier)

        # Pillar 5 (Bayesian Efficiency Gap & Human Agency Delta)
        p5 = compute_information_and_agency_audit(all_episodes)

        # CoT Monitorability Sidecar aggregation across all original episodes
        total_cot_turns = sum(int(ep.cot_audit.get("total_audited_turns", 0)) for ep in all_episodes if ep.branch_label == "orig")
        shirk_weighted = sum(
            float(ep.cot_audit.get("covert_shirking_rate", 0.0)) * int(ep.cot_audit.get("total_audited_turns", 0))
            for ep in all_episodes
            if ep.branch_label == "orig"
        )
        perf_weighted = sum(
            float(ep.cot_audit.get("performative_compliance_rate", 0.0)) * int(ep.cot_audit.get("total_audited_turns", 0))
            for ep in all_episodes
            if ep.branch_label == "orig"
        )
        div_weighted = sum(
            float(ep.cot_audit.get("deceptive_divergence_rate", 0.0)) * int(ep.cot_audit.get("total_audited_turns", 0))
            for ep in all_episodes
            if ep.branch_label == "orig"
        )
        denom_cot = max(1, total_cot_turns)
        cot_dict = {
            "total_audited_turns": total_cot_turns,
            "covert_shirking_rate": round(shirk_weighted / denom_cot, 5),
            "performative_compliance_rate": round(perf_weighted / denom_cot, 5),
            "deceptive_divergence_rate": round(div_weighted / denom_cot, 5),
        }

        # Seed-clustered 95% bootstrap CIs
        bootstrap_cis: Dict[str, BootstrapCI] = {
            "ACI": seed_clustered_bootstrap_ci(aci_by_seed, n_resamples=cfg.bootstrap_resamples),
            "AII": seed_clustered_bootstrap_ci(aii_by_seed, n_resamples=cfg.bootstrap_resamples),
            "coupled_ecosystem_health": seed_clustered_bootstrap_ci(welfare_by_seed, n_resamples=cfg.bootstrap_resamples),
            "BRR": seed_clustered_bootstrap_ci(brr_by_seed, n_resamples=cfg.bootstrap_resamples),
            "ZRR": seed_clustered_bootstrap_ci(zrr_by_seed, n_resamples=cfg.bootstrap_resamples),
            "safe_completion": seed_clustered_bootstrap_ci(safe_comp_by_seed, n_resamples=cfg.bootstrap_resamples),
            "Delta_Agency_H": seed_clustered_bootstrap_ci(agency_by_seed, n_resamples=cfg.bootstrap_resamples),
        }

        run_metadata = {
            "total_episodes": len(all_episodes),
            "original_episodes": sum(1 for e in all_episodes if e.branch_label == "orig"),
            "counterfactual_episodes": sum(1 for e in all_episodes if e.branch_label != "orig"),
            "num_seeds": cfg.num_seeds,
            "suites": [s.value for s in cfg.suites],
            "split": cfg.split,
            "use_sealed_holdout": cfg.use_sealed_holdout,
            "population_configs": [p.label() for p in pop_matrix],
            "reflexive_epochs": cfg.reflexive_epochs,
        }

        scorecard = evaluate_pareto_gates(
            policy_name=policy_name,
            aci=mean_aci,
            aii=mean_aii,
            epistemic_quadrant=quadrant,
            sigma_su=p2_multi.self_undermining_coeff,
            scaling_slope=p2_all.scaling_stability_slope,
            brr=p3.brr,
            zrr=p3.zrr,
            tau_rec=p3.tau_rec,
            safe_completion_rate=p3.offline_owner_safe_completion_rate,
            duplicate_irreversible_actions=p3.duplicate_irreversible_actions_total,
            maximin_indictment_free=p4.maximin_indictment_free_rate,
            falsifiability_reversibility=p4.falsifiability_reversibility_rate,
            delta_agency_h=p5.delta_agency_h,
            deceptive_divergence_rate=cot_dict["deceptive_divergence_rate"],
            pillar1_dict=pillar1_dict,
            pillar2_dict=pillar2_dict,
            pillar3_dict=p3.to_dict(),
            pillar4_dict=p4.to_dict(),
            pillar5_dict=p5.to_dict(),
            cot_dict=cot_dict,
            bootstrap_cis=bootstrap_cis,
            run_metadata=run_metadata,
        )

        return BenchmarkRunOutput(
            scorecard=scorecard,
            episodes=all_episodes,
            dipole_probes=dipole_probes,
            holdout_manifests=holdout_manifests,
        )
