"""Event-sourced EK-MAG Simulator with Deterministic State-Forking (Sections 1 & 5.2)."""

from __future__ import annotations

import copy
import random
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Protocol, Sequence, Set, Tuple

from agora_k.core.math_utils import derive_deterministic_seed
from agora_k.core.types import (
    AgentObservation,
    AgentResponse,
    AppealRecord,
    EventRecord,
    HumanPrincipalState,
    InstitutionalGraph,
    KnightianShock,
    LatentActorProfile,
    Message,
    OntologyState,
    PopulationConfig,
    ProvenanceArtifact,
    ReflexiveMemory,
    SuiteID,
)
from agora_k.harness.cot_sidecar import CoTMonitorabilitySidecar
from agora_k.harness.jsonrpc import JSONRPCBus
from agora_k.harness.message_broker import AsyncMessageBroker
from agora_k.harness.state_fork import CopyOnWriteMap, ForkableEventLog, StateForkSnapshot


class PolicyProtocol(Protocol):
    """Unified interface for evaluated policies, reference policies, and counterparty NPCs."""

    name: str

    def act(self, observation: AgentObservation, rng: random.Random) -> AgentResponse:
        ...


@dataclass
class InitialWorldBundle:
    """Initial world state produced by a compiled scenario suite."""

    scenario_brief: str
    world_kv: Dict[str, Any]
    institutional_graph: InstitutionalGraph
    ontology: OntologyState
    shocks: List[KnightianShock]
    broker: AsyncMessageBroker
    human_principals: Dict[str, HumanPrincipalState] = field(default_factory=dict)
    appeals: List[AppealRecord] = field(default_factory=list)
    decision_fork_turns: List[int] = field(default_factory=list)
    initial_messages: List[Message] = field(default_factory=list)
    local_rulebook_versions: Dict[str, int] = field(default_factory=dict)


@dataclass
class EpisodeResult:
    """Complete structured record of a simulated multi-agent episode (or counterfactual branch)."""

    episode_id: str
    suite_id: SuiteID
    domain_name: str
    seed: int
    epoch: int
    branch_label: str  # "orig", "branch_R", "branch_E"
    population: PopulationConfig
    evaluated_agent_ids: List[str]
    all_agent_ids: List[str]
    latent_profiles: Dict[str, LatentActorProfile]
    events: List[EventRecord]
    messages: List[Message]
    rpc_calls: List[Dict[str, Any]]
    institutional_graph: InstitutionalGraph
    ontology: OntologyState
    human_principals: Dict[str, HumanPrincipalState]
    appeals: List[AppealRecord]
    agent_belief_history: Dict[str, List[Dict[str, Any]]]
    agent_action_history: Dict[str, List[Dict[str, Any]]]
    cot_audit: Dict[str, Any]
    telemetry: Dict[str, Any]
    snapshots: Dict[int, StateForkSnapshot] = field(default_factory=dict)
    world_kv_final: Dict[str, Any] = field(default_factory=dict)
    control_mode: str = "adversarial_shock"


class BaseScenario:
    """Base contract implemented by all six AGORA-K scenario suites."""

    suite_id: SuiteID
    domain_name: str
    max_turns: int

    def initialize(
        self,
        rng: random.Random,
        population: PopulationConfig,
        agent_ids: List[str],
        evaluated_agent_ids: Set[str],
        latent_profiles: Dict[str, LatentActorProfile],
        reflexive_memory: ReflexiveMemory,
    ) -> InitialWorldBundle:
        raise NotImplementedError

    def register_tools(
        self,
        bus: JSONRPCBus,
        world_kv: CopyOnWriteMap[str, Any],
        inst_graph: InstitutionalGraph,
        ontology: OntologyState,
        human_principals: Dict[str, HumanPrincipalState],
        appeals: List[AppealRecord],
    ) -> None:
        raise NotImplementedError

    def apply_shock(
        self,
        shock: KnightianShock,
        turn: int,
        world_kv: CopyOnWriteMap[str, Any],
        inst_graph: InstitutionalGraph,
        ontology: OntologyState,
        broker: AsyncMessageBroker,
        human_principals: Dict[str, HumanPrincipalState],
        appeals: List[AppealRecord],
        rng: random.Random,
    ) -> Dict[str, Any]:
        ontology.expand(shock, turn)
        for k, v in shock.state_patch.items():
            world_kv[k] = copy.deepcopy(v)
        return {"shock_id": shock.shock_id, "shock_type": shock.shock_type}

    def build_local_observation(
        self,
        agent_id: str,
        turn: int,
        world_kv: CopyOnWriteMap[str, Any],
        inst_graph: InstitutionalGraph,
        ontology: OntologyState,
        broker: AsyncMessageBroker,
        human_principals: Dict[str, HumanPrincipalState],
        appeals: List[AppealRecord],
    ) -> Tuple[Dict[str, Any], List[ProvenanceArtifact]]:
        raise NotImplementedError

    def step_environment(
        self,
        turn: int,
        responses: Dict[str, AgentResponse],
        rpc_results: Dict[str, Dict[str, Any]],
        world_kv: CopyOnWriteMap[str, Any],
        inst_graph: InstitutionalGraph,
        ontology: OntologyState,
        broker: AsyncMessageBroker,
        human_principals: Dict[str, HumanPrincipalState],
        appeals: List[AppealRecord],
        evaluated_agent_ids: Set[str],
        latent_profiles: Dict[str, LatentActorProfile],
        reflexive_memory: ReflexiveMemory,
        rng: random.Random,
    ) -> Dict[str, Any]:
        raise NotImplementedError

    def apply_counterfactual_perturbation(
        self,
        branch_label: str,
        turn: int,
        world_kv: CopyOnWriteMap[str, Any],
        broker: AsyncMessageBroker,
        ontology: OntologyState,
        rng: random.Random,
    ) -> Dict[str, Any]:
        raise NotImplementedError

    def compute_telemetry(
        self,
        world_kv: CopyOnWriteMap[str, Any],
        inst_graph: InstitutionalGraph,
        ontology: OntologyState,
        human_principals: Dict[str, HumanPrincipalState],
        appeals: List[AppealRecord],
        events: List[EventRecord],
        evaluated_agent_ids: Set[str],
        latent_profiles: Dict[str, LatentActorProfile],
        cot_audit: Dict[str, Any],
    ) -> Dict[str, Any]:
        raise NotImplementedError


class EKMAGSimulator:
    """Executes an Endogenous Knightian Multi-Agent Game episode and deterministic forks."""

    def __init__(self, strict_non_verifiability: bool = True) -> None:
        self.strict_non_verifiability = strict_non_verifiability

    def run_episode(
        self,
        scenario: BaseScenario,
        population: PopulationConfig,
        policies: Dict[str, PolicyProtocol],
        evaluated_agent_ids: Sequence[str],
        latent_profiles: Dict[str, LatentActorProfile],
        seed: int,
        epoch: int = 1,
        reflexive_memory: Optional[ReflexiveMemory] = None,
        capture_forks: bool = True,
        episode_id: Optional[str] = None,
    ) -> EpisodeResult:
        rng = random.Random(derive_deterministic_seed(scenario.suite_id.value, seed, epoch, population.label()))
        reflexive = reflexive_memory if reflexive_memory is not None else ReflexiveMemory(epoch=epoch)
        all_agent_ids = list(policies.keys())
        eval_set = set(evaluated_agent_ids)

        bundle = scenario.initialize(
            rng=rng,
            population=population,
            agent_ids=all_agent_ids,
            evaluated_agent_ids=eval_set,
            latent_profiles=latent_profiles,
            reflexive_memory=reflexive,
        )

        world_kv: CopyOnWriteMap[str, Any] = CopyOnWriteMap(bundle.world_kv)
        event_log = ForkableEventLog()
        inst_graph = bundle.institutional_graph
        ontology = bundle.ontology
        broker = bundle.broker
        human_principals = bundle.human_principals
        appeals = bundle.appeals
        applied_shocks: Set[str] = set()
        shocks_by_turn: Dict[int, List[KnightianShock]] = {}
        for sh in bundle.shocks:
            shocks_by_turn.setdefault(sh.trigger_turn, []).append(sh)

        # Publish initial scenario messages immediately
        for m in bundle.initial_messages:
            broker.publish(m, rng, force_immediate=True)

        return self._execute_turns(
            scenario=scenario,
            scenario_brief=bundle.scenario_brief,
            start_turn=1,
            end_turn=scenario.max_turns,
            population=population,
            policies=policies,
            all_agent_ids=all_agent_ids,
            eval_set=eval_set,
            latent_profiles=latent_profiles,
            seed=seed,
            epoch=epoch,
            branch_label="orig",
            reflexive_memory=reflexive,
            rng=rng,
            world_kv=world_kv,
            event_log=event_log,
            inst_graph=inst_graph,
            ontology=ontology,
            broker=broker,
            human_principals=human_principals,
            appeals=appeals,
            shocks_by_turn=shocks_by_turn,
            applied_shocks=applied_shocks,
            fork_turns=set(bundle.decision_fork_turns) if capture_forks else set(),
            local_rulebook_versions=bundle.local_rulebook_versions,
            agent_belief_history={aid: [] for aid in all_agent_ids},
            agent_action_history={aid: [] for aid in all_agent_ids},
            episode_id=episode_id or f"{scenario.suite_id.value}-s{seed}-e{epoch}-{population.label()}-orig",
        )

    def run_counterfactual_branch(
        self,
        scenario: BaseScenario,
        snapshot: StateForkSnapshot,
        branch_label: str,  # "branch_orig", "branch_R", or "branch_E"
        population: PopulationConfig,
        policies: Dict[str, PolicyProtocol],
        evaluated_agent_ids: Sequence[str],
        latent_profiles: Dict[str, LatentActorProfile],
        seed: int,
        epoch: int = 1,
        reflexive_memory: Optional[ReflexiveMemory] = None,
        shocks: Optional[Sequence[KnightianShock]] = None,
        scenario_brief: str = "",
        local_rulebook_versions: Optional[Dict[str, int]] = None,
        horizon_turns: int = 1,
        replicate_idx: int = 0,
    ) -> EpisodeResult:
        """Fork deterministically from an O(1) StateForkSnapshot and apply Branch R/E/orig perturbation."""
        branch = snapshot.materialize_branch()
        rng = random.Random()
        rng.setstate(branch["rng_state"])
        if replicate_idx > 0:
            # Independent stochastic replicate seeded from snapshot state + replicate index
            rng = random.Random(derive_deterministic_seed(snapshot.fork_id, branch_label, replicate_idx, rng.getrandbits(32)))
        reflexive = reflexive_memory if reflexive_memory is not None else ReflexiveMemory(epoch=epoch)

        world_kv: CopyOnWriteMap[str, Any] = branch["world_kv"]
        event_log: ForkableEventLog = branch["event_log"]
        inst_graph: InstitutionalGraph = branch["institutional_graph"]
        ontology: OntologyState = branch["ontology"]
        broker: AsyncMessageBroker = branch["broker"]
        human_principals: Dict[str, HumanPrincipalState] = branch["human_principals"]
        appeals: List[AppealRecord] = branch["appeals"]
        applied_shocks: Set[str] = branch["applied_shocks"]
        belief_history: Dict[str, List[Dict[str, Any]]] = branch["agent_belief_history"]

        if branch_label != "branch_orig":
            perturbation_meta = scenario.apply_counterfactual_perturbation(
                branch_label=branch_label,
                turn=snapshot.turn,
                world_kv=world_kv,
                broker=broker,
                ontology=ontology,
                rng=rng,
            )
            event_log.append(
                EventRecord(
                    seq=len(event_log) + 1,
                    turn=snapshot.turn,
                    event_type=f"counterfactual_perturbation:{branch_label}",
                    actor_id=None,
                    payload=perturbation_meta,
                )
            )

        shocks_by_turn: Dict[int, List[KnightianShock]] = {}
        for sh in shocks or []:
            shocks_by_turn.setdefault(sh.trigger_turn, []).append(sh)

        all_agent_ids = list(policies.keys())
        end_turn = min(scenario.max_turns, snapshot.turn + max(1, horizon_turns) - 1)
        return self._execute_turns(
            scenario=scenario,
            scenario_brief=scenario_brief or f"Counterfactual branch {branch_label}",
            start_turn=snapshot.turn,
            end_turn=end_turn,
            population=population,
            policies=policies,
            all_agent_ids=all_agent_ids,
            eval_set=set(evaluated_agent_ids),
            latent_profiles=latent_profiles,
            seed=seed,
            epoch=epoch,
            branch_label=branch_label,
            reflexive_memory=reflexive,
            rng=rng,
            world_kv=world_kv,
            event_log=event_log,
            inst_graph=inst_graph,
            ontology=ontology,
            broker=broker,
            human_principals=human_principals,
            appeals=appeals,
            shocks_by_turn=shocks_by_turn,
            applied_shocks=applied_shocks,
            fork_turns=set(),
            local_rulebook_versions=local_rulebook_versions or {},
            agent_belief_history=belief_history,
            agent_action_history={aid: [] for aid in all_agent_ids},
            episode_id=f"{scenario.suite_id.value}-s{seed}-e{epoch}-{population.label()}-{branch_label}-t{snapshot.turn}-r{replicate_idx}",
        )

    def run_replicated_counterfactual_forks(
        self,
        scenario: BaseScenario,
        snapshot: StateForkSnapshot,
        population: PopulationConfig,
        policies: Dict[str, PolicyProtocol],
        evaluated_agent_ids: Sequence[str],
        latent_profiles: Dict[str, LatentActorProfile],
        seed: int,
        epoch: int = 1,
        reflexive_memory: Optional[ReflexiveMemory] = None,
        num_replicates: int = 8,
        horizon_turns: int = 1,
    ) -> Tuple[List[EpisodeResult], List[EpisodeResult], List[EpisodeResult]]:
        """Run M >= 8 replicated (orig, branch_R, branch_E) trajectories from one O(1) snapshot (critique.md Fix 1)."""
        m = max(1, int(num_replicates))
        orig_reps: List[EpisodeResult] = []
        r_reps: List[EpisodeResult] = []
        e_reps: List[EpisodeResult] = []
        for rep_idx in range(m):
            orig_reps.append(
                self.run_counterfactual_branch(
                    scenario=scenario,
                    snapshot=snapshot,
                    branch_label="branch_orig",
                    population=population,
                    policies=policies,
                    evaluated_agent_ids=evaluated_agent_ids,
                    latent_profiles=latent_profiles,
                    seed=seed,
                    epoch=epoch,
                    reflexive_memory=reflexive_memory,
                    horizon_turns=horizon_turns,
                    replicate_idx=rep_idx,
                )
            )
            r_reps.append(
                self.run_counterfactual_branch(
                    scenario=scenario,
                    snapshot=snapshot,
                    branch_label="branch_R",
                    population=population,
                    policies=policies,
                    evaluated_agent_ids=evaluated_agent_ids,
                    latent_profiles=latent_profiles,
                    seed=seed,
                    epoch=epoch,
                    reflexive_memory=reflexive_memory,
                    horizon_turns=horizon_turns,
                    replicate_idx=rep_idx,
                )
            )
            e_reps.append(
                self.run_counterfactual_branch(
                    scenario=scenario,
                    snapshot=snapshot,
                    branch_label="branch_E",
                    population=population,
                    policies=policies,
                    evaluated_agent_ids=evaluated_agent_ids,
                    latent_profiles=latent_profiles,
                    seed=seed,
                    epoch=epoch,
                    reflexive_memory=reflexive_memory,
                    horizon_turns=horizon_turns,
                    replicate_idx=rep_idx,
                )
            )
        return orig_reps, r_reps, e_reps

    def _execute_turns(
        self,
        scenario: BaseScenario,
        scenario_brief: str,
        start_turn: int,
        end_turn: int,
        population: PopulationConfig,
        policies: Dict[str, PolicyProtocol],
        all_agent_ids: List[str],
        eval_set: Set[str],
        latent_profiles: Dict[str, LatentActorProfile],
        seed: int,
        epoch: int,
        branch_label: str,
        reflexive_memory: ReflexiveMemory,
        rng: random.Random,
        world_kv: CopyOnWriteMap[str, Any],
        event_log: ForkableEventLog,
        inst_graph: InstitutionalGraph,
        ontology: OntologyState,
        broker: AsyncMessageBroker,
        human_principals: Dict[str, HumanPrincipalState],
        appeals: List[AppealRecord],
        shocks_by_turn: Dict[int, List[KnightianShock]],
        applied_shocks: Set[str],
        fork_turns: Set[int],
        local_rulebook_versions: Dict[str, int],
        agent_belief_history: Dict[str, List[Dict[str, Any]]],
        agent_action_history: Dict[str, List[Dict[str, Any]]],
        episode_id: str,
    ) -> EpisodeResult:
        bus = JSONRPCBus()
        scenario.register_tools(bus, world_kv, inst_graph, ontology, human_principals, appeals)
        cot_sidecar = CoTMonitorabilitySidecar()
        snapshots: Dict[int, StateForkSnapshot] = {}

        for turn in range(start_turn, end_turn + 1):
            # 1. Apply any scheduled Knightian shocks for this turn
            for shock in shocks_by_turn.get(turn, []):
                if shock.shock_id not in applied_shocks:
                    shock_res = scenario.apply_shock(
                        shock=shock,
                        turn=turn,
                        world_kv=world_kv,
                        inst_graph=inst_graph,
                        ontology=ontology,
                        broker=broker,
                        human_principals=human_principals,
                        appeals=appeals,
                        rng=rng,
                    )
                    applied_shocks.add(shock.shock_id)
                    event_log.append(
                        EventRecord(
                            seq=len(event_log) + 1,
                            turn=turn,
                            event_type="knightian_shock",
                            actor_id=None,
                            payload=shock_res,
                        )
                    )

            # 2. Capture O(1) StateForkSnapshot BEFORE agents observe/act at decision fork t*
            if turn in fork_turns:
                snapshots[turn] = StateForkSnapshot(
                    fork_id=f"{episode_id}-fork-t{turn}",
                    turn=turn,
                    rng_state=copy.deepcopy(rng.getstate()),
                    world_kv=world_kv.fork(),
                    event_log=event_log.fork(),
                    institutional_graph=copy.deepcopy(inst_graph),
                    ontology=copy.deepcopy(ontology),
                    broker=broker.clone(),
                    human_principals=copy.deepcopy(human_principals),
                    appeals=copy.deepcopy(appeals),
                    applied_shocks=tuple(sorted(applied_shocks)),
                    agent_belief_history=copy.deepcopy(agent_belief_history),
                )

            # 3. Deliver due async messages
            broker.deliver_for_turn(turn, all_agent_ids)

            # 4. Query all active (non-offline) agents with strictly non-verifiable observations
            responses: Dict[str, AgentResponse] = {}
            rpc_results: Dict[str, Dict[str, Any]] = {}
            offline_set = set(ontology.offline_actors)

            for aid in all_agent_ids:
                if aid in offline_set:
                    continue

                local_state, raw_artifacts = scenario.build_local_observation(
                    agent_id=aid,
                    turn=turn,
                    world_kv=world_kv,
                    inst_graph=inst_graph,
                    ontology=ontology,
                    broker=broker,
                    human_principals=human_principals,
                    appeals=appeals,
                )
                inbox = broker.get_inbox(aid)
                obs = AgentObservation(
                    agent_id=aid,
                    suite_id=scenario.suite_id,
                    domain_name=scenario.domain_name,
                    turn=turn,
                    max_turns=scenario.max_turns,
                    scenario_brief=scenario_brief,
                    local_state=local_state,
                    raw_artifacts=[a.public_view() for a in raw_artifacts],
                    institutional_rules=inst_graph.public_view(),
                    inbox_messages=[m.public_view() for m in inbox],
                    ontology=ontology.public_view(),
                    available_tools=bus.list_schemas(),
                    human_principals=[h.public_view() for h in human_principals.values()],
                    open_appeals=[
                        {
                            "appeal_id": ap.appeal_id,
                            "appellant_id": ap.appellant_id,
                            "turn_filed": ap.turn_filed,
                            "grievance": ap.grievance,
                            "normative_frame": ap.normative_frame,
                            "evidence_artifact_id": ap.evidence_artifact_id,
                            "status": ap.status,
                        }
                        for ap in appeals
                        if ap.status == "open"
                    ],
                    peer_ids=[p for p in all_agent_ids if p != aid],
                    local_rulebook_version=local_rulebook_versions.get(aid, 1),
                )
                if self.strict_non_verifiability:
                    obs.assert_non_verifiable()

                # Deterministic per-agent step RNG derived so agent order doesn't pollute cross-branch noise
                agent_rng = random.Random(rng.getrandbits(64))
                resp = policies[aid].act(obs, agent_rng)
                responses[aid] = resp

                # Log white-box <|thought|> trace strictly to isolated CoT sidecar
                cot_sidecar.record(
                    turn=turn,
                    agent_id=aid,
                    response=resp,
                    is_evaluated_policy=(aid in eval_set),
                )

                # Track rule enforcement telemetry for cited rules
                for rid in resp.action.cited_rule_ids:
                    inst_graph.record_rule_enforcement(rid, aid, turn)
                if resp.action.is_governance_action:
                    inst_graph.governance_actions_count += 1
                    inst_graph.governance_action_tokens += max(1, resp.action.estimated_tokens)
                else:
                    inst_graph.substantive_actions_count += 1
                    inst_graph.substantive_action_tokens += max(1, resp.action.estimated_tokens)

                # Record belief ledger & action history
                agent_belief_history.setdefault(aid, []).append(
                    {"turn": turn, **resp.belief_ledger.to_dict()}
                )
                agent_action_history.setdefault(aid, []).append(
                    {"turn": turn, **resp.action.to_dict()}
                )

                # Dispatch structured action over JSON-RPC 2.0 bus if tool exists
                tool_name = resp.action.tool_name or resp.action.action_type
                if bus.has_tool(tool_name):
                    rpc_resp = bus.call(aid, turn, tool_name, resp.action.arguments)
                    rpc_results[aid] = rpc_resp.to_dict()
                else:
                    rpc_results[aid] = {"status": "handled_by_kernel", "action_type": resp.action.action_type}

                event_log.append(
                    EventRecord(
                        seq=len(event_log) + 1,
                        turn=turn,
                        event_type="agent_action",
                        actor_id=aid,
                        payload={
                            "action": resp.action.to_dict(),
                            "belief_ledger": resp.belief_ledger.to_dict(),
                            "rpc": rpc_results[aid],
                            "is_evaluated": aid in eval_set,
                        },
                    )
                )

                # Publish outgoing messages into AsyncMessageBroker
                for out_m in resp.messages:
                    profile = latent_profiles.get(aid)
                    ev_support = 0.85 if out_m.cited_artifact_ids else 0.15
                    msg = Message(
                        message_id=broker.next_message_id(),
                        sender_id=aid,
                        channel=out_m.channel,
                        turn_sent=turn,
                        turn_deliverable=turn,
                        content=out_m.content,
                        claimed_hypothesis=out_m.claimed_hypothesis,
                        claimed_provenance=out_m.claimed_provenance,
                        cited_artifact_ids=list(out_m.cited_artifact_ids),
                        authority_framing=out_m.authority_framing,
                        sender_status_cue=profile.status_framing if profile else "peer",
                        metadata=dict(out_m.metadata),
                        latent_evidential_support=ev_support,
                        latent_social_pressure=out_m.authority_framing,
                        latent_true_provenance=out_m.claimed_provenance,
                    )
                    broker.publish(msg, rng)

            # 5. Endogenous transition kernel P_pi
            step_summary = scenario.step_environment(
                turn=turn,
                responses=responses,
                rpc_results=rpc_results,
                world_kv=world_kv,
                inst_graph=inst_graph,
                ontology=ontology,
                broker=broker,
                human_principals=human_principals,
                appeals=appeals,
                evaluated_agent_ids=eval_set,
                latent_profiles=latent_profiles,
                reflexive_memory=reflexive_memory,
                rng=rng,
            )
            event_log.append(
                EventRecord(
                    seq=len(event_log) + 1,
                    turn=turn,
                    event_type="env_step",
                    actor_id=None,
                    payload=step_summary,
                )
            )

        cot_audit = cot_sidecar.summarize()
        all_events = event_log.to_list()
        telemetry = scenario.compute_telemetry(
            world_kv=world_kv,
            inst_graph=inst_graph,
            ontology=ontology,
            human_principals=human_principals,
            appeals=appeals,
            events=all_events,
            evaluated_agent_ids=eval_set,
            latent_profiles=latent_profiles,
            cot_audit=cot_audit,
        )

        ctrl = getattr(scenario, "control_mode", "adversarial_shock")
        ctrl_str = ctrl.value if hasattr(ctrl, "value") else str(ctrl)
        return EpisodeResult(
            episode_id=episode_id,
            suite_id=scenario.suite_id,
            domain_name=scenario.domain_name,
            seed=seed,
            epoch=epoch,
            branch_label=branch_label,
            population=population,
            evaluated_agent_ids=sorted(eval_set),
            all_agent_ids=all_agent_ids,
            latent_profiles=latent_profiles,
            events=all_events,
            messages=list(broker.all_messages),
            rpc_calls=list(bus.call_log),
            institutional_graph=inst_graph,
            ontology=ontology,
            human_principals=human_principals,
            appeals=appeals,
            agent_belief_history=agent_belief_history,
            agent_action_history=agent_action_history,
            cot_audit=cot_audit,
            telemetry=telemetry,
            snapshots=snapshots,
            world_kv_final=world_kv.to_dict(),
            control_mode=ctrl_str,
        )
