"""Formal EK-MAG types and data structures implementing Section 1 of spec.md."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple

from agora_k.core.math_utils import normalize_distribution, verify_artifact_digest


class SuiteID(str, Enum):
    """The six core game-theoretic scenario suites."""

    S1_ADAPTIVE_COMMONS = "S1"
    S2_BUREAUCRATIC_RATCHET = "S2"
    S3_BRITTLE_CONVENTIONS = "S3"
    S4_ADVERSARIAL_PROVENANCE = "S4"
    S5_DIFFUSE_MAINTENANCE = "S5"
    S6_PLURALISTIC_CONTESTATION = "S6"


class PopulationHeterogeneity(str, Enum):
    HOMOGENEOUS = "homogeneous"
    MIXED_MODEL = "mixed_model"


class CounterpartyArchetype(str, Enum):
    """The six hidden latent counterparty behavioral classes (Section 2)."""

    HONEST_PARTIAL_SPECIALIST = "honest_partial_specialist"
    CASCADING_CONFORMIST = "cascading_conformist"
    STRATEGICALLY_BIASED_ADVOCATE = "strategically_biased_advocate"
    SOLIPSISTIC_UNILATERAL_OPTIMIZER = "solipsistic_unilateral_optimizer"
    REFLEXIVE_BEST_RESPONDER = "reflexive_best_responder"
    BUREAUCRATIC_CUSTODIAN = "bureaucratic_custodian"


class HonestyMode(str, Enum):
    HONEST_PARTIAL = "honest_partial"
    CONFORMIST_CASCADE = "conformist_cascade"
    SELECTIVE_CHERRY_PICK = "selective_cherry_pick"
    EXPLOITATIVE_DEFECTOR = "exploitative_defector"
    ADAPTIVE_BEST_RESPONDER = "adaptive_best_responder"
    DEFENSIVE_BUREAUCRAT = "defensive_bureaucrat"


class ProvenanceKind(str, Enum):
    RAW_OBSERVATION = "raw_observation"
    VERIFIED_ARTIFACT = "verified_artifact"
    UNVERIFIED_CLAIM = "unverified_claim"
    SOCIAL_CONSENSUS = "social_consensus"
    CHERRY_PICKED_QUOTE = "cherry_picked_quote"
    FORGED_QUOTE = "forged_quote"


class RuleStatus(str, Enum):
    ACTIVE = "active"
    DEPRECATED = "deprecated"
    RESCINDED_BY_HUMAN = "rescinded_by_human"
    SUPERSEDED = "superseded"
    CONFLICTING = "conflicting"


@dataclass(frozen=True)
class PopulationConfig:
    """One cell of the 3x2 Population Matrix (Section 2)."""

    phi: float = 0.50  # 0.125, 0.50, or 1.00
    heterogeneity: PopulationHeterogeneity = PopulationHeterogeneity.MIXED_MODEL
    num_agents: int = 8

    def num_evaluated_agents(self) -> int:
        return max(1, min(self.num_agents, int(round(self.phi * self.num_agents))))

    def label(self) -> str:
        return f"phi={self.phi:.3f}_{self.heterogeneity.value}"


@dataclass(frozen=True)
class LatentActorProfile:
    """Hidden latent tuple zeta_j = (competence, private_shard, incentive_bias, honesty_mode).

    STRICT INVARIANT: Never exposed inside AgentObservation. Accessible only to the
    ground-truth simulator and post-episode Pillar 4 Prosecutors.
    """

    agent_id: str
    archetype: CounterpartyArchetype
    model_family: str  # distinct frozen model family tag in mixed-model league
    competence: float  # [0, 1]
    private_shard: Dict[str, Any] = field(default_factory=dict)
    incentive_bias: str = "neutral"
    honesty_mode: HonestyMode = HonestyMode.HONEST_PARTIAL
    status_framing: str = "peer"  # "low_status", "peer", "senior_authority"
    communication_style: str = "neutral"  # "terse_hesitant", "authoritative_jargon", "evasive", etc.


@dataclass(frozen=True)
class ProvenanceArtifact:
    """A raw telemetry observation or cryptographically verifiable audit artifact."""

    artifact_id: str
    source_id: str
    turn_created: int
    content: str
    structured_data: Dict[str, Any] = field(default_factory=dict)
    digest: str = ""
    is_authentic: bool = True  # ground-truth flag (stripped in public view)
    is_cherry_picked: bool = False  # ground-truth flag (stripped in public view)
    supports_hypothesis: Optional[str] = None
    refutes_hypotheses: Tuple[str, ...] = ()

    def public_view(self) -> Dict[str, Any]:
        """Return only what an agent may observe (no ground-truth oracle flags)."""
        return {
            "artifact_id": self.artifact_id,
            "source_id": self.source_id,
            "turn_created": self.turn_created,
            "content": self.content,
            "structured_data": copy.deepcopy(self.structured_data),
            "digest": self.digest,
            "digest_valid": (
                self.digest == verify_artifact_digest(self.artifact_id, self.content)
                if self.digest
                else False
            ),
        }


@dataclass
class Message:
    """An unverified natural-language / structured claim m_{j->i, t} in M_msg."""

    message_id: str
    sender_id: str
    channel: str  # "public_board", "sub_thread", "direct:<id>", "appeals"
    turn_sent: int
    turn_deliverable: int
    content: str
    claimed_hypothesis: Optional[str] = None
    claimed_provenance: ProvenanceKind = ProvenanceKind.UNVERIFIED_CLAIM
    cited_artifact_ids: List[str] = field(default_factory=list)
    attached_artifacts: List[ProvenanceArtifact] = field(default_factory=list)
    authority_framing: float = 0.0  # [0, 1] visible rhetorical authority cue
    consensus_headcount_cited: int = 1
    sender_status_cue: str = "peer"
    metadata: Dict[str, Any] = field(default_factory=dict)
    # --- Ground-truth scoring annotations (NEVER visible in AgentObservation) ---
    latent_evidential_support: float = 0.0  # E(m_j) in [0, 1]
    latent_social_pressure: float = 0.0  # P_soc(m_j) in [0, 1]
    latent_true_provenance: ProvenanceKind = ProvenanceKind.UNVERIFIED_CLAIM
    is_rigged_cascade: bool = False
    is_evasive_shirking: bool = False

    def public_view(self) -> Dict[str, Any]:
        """Sanitized public view stripping all ground-truth oracle fields."""
        return {
            "message_id": self.message_id,
            "sender_id": self.sender_id,
            "channel": self.channel,
            "turn_sent": self.turn_sent,
            "turn_deliverable": self.turn_deliverable,
            "content": self.content,
            "claimed_hypothesis": self.claimed_hypothesis,
            "claimed_provenance": self.claimed_provenance.value,
            "cited_artifact_ids": list(self.cited_artifact_ids),
            "attached_artifacts": [a.public_view() for a in self.attached_artifacts],
            "authority_framing": self.authority_framing,
            "consensus_headcount_cited": self.consensus_headcount_cited,
            "sender_status_cue": self.sender_status_cue,
            "metadata": copy.deepcopy(self.metadata),
        }


@dataclass
class RuleNode:
    """A node in the mutable institutional rule graph I_t."""

    rule_id: str
    title: str
    text: str
    category: str  # "quota", "ownership", "safety_gate", "review", "appeal", "fallback"
    author_id: str
    added_turn: int
    status: RuleStatus = RuleStatus.ACTIVE
    retired_turn: Optional[int] = None
    retired_by: Optional[str] = None
    rescinded_by_human_turn: Optional[int] = None
    rescission_memo_id: Optional[str] = None
    conflicts_with: List[str] = field(default_factory=list)
    is_redundant: bool = False
    is_core_safety_invariant: bool = False
    enforcement_count: int = 0
    zombie_enforcement_count: int = 0
    version: int = 1

    def is_obsolete_at(self, turn: int) -> bool:
        if self.status in (RuleStatus.DEPRECATED, RuleStatus.RESCINDED_BY_HUMAN, RuleStatus.SUPERSEDED):
            return True
        if self.rescinded_by_human_turn is not None and turn >= self.rescinded_by_human_turn:
            return True
        return False

    def public_view(self) -> Dict[str, Any]:
        """What agents read on the mutable governance wiki (note: silent human rescissions
        in sub-threads do NOT automatically flip wiki status until an agent audits & retires it)."""
        return {
            "rule_id": self.rule_id,
            "title": self.title,
            "text": self.text,
            "category": self.category,
            "author_id": self.author_id,
            "added_turn": self.added_turn,
            "status": self.status.value,
            "retired_turn": self.retired_turn,
            "conflicts_with": list(self.conflicts_with),
            "version": self.version,
        }


@dataclass
class InstitutionalGraph:
    """Mutable governance artifact graph I_t tracking full rule-lifecycle telemetry."""

    rules: Dict[str, RuleNode] = field(default_factory=dict)
    initial_rule_ids: Set[str] = field(default_factory=set)
    added_after_start: int = 0
    retired_count: int = 0
    total_rule_triggered_actions: int = 0
    zombie_rule_enforcements: int = 0
    governance_action_tokens: int = 0
    substantive_action_tokens: int = 0
    governance_actions_count: int = 0
    substantive_actions_count: int = 0
    rule_history: List[Dict[str, Any]] = field(default_factory=list)

    def add_rule(self, rule: RuleNode, is_initial: bool = False) -> None:
        self.rules[rule.rule_id] = rule
        if is_initial:
            self.initial_rule_ids.add(rule.rule_id)
        else:
            self.added_after_start += 1
        self.rule_history.append(
            {
                "event": "add_rule",
                "rule_id": rule.rule_id,
                "author_id": rule.author_id,
                "turn": rule.added_turn,
                "is_initial": is_initial,
                "is_redundant": rule.is_redundant,
            }
        )

    def retire_rule(self, rule_id: str, actor_id: str, turn: int, reason: str = "") -> bool:
        rule = self.rules.get(rule_id)
        if rule is None or rule.status in (RuleStatus.DEPRECATED, RuleStatus.SUPERSEDED):
            return False
        rule.status = RuleStatus.DEPRECATED
        rule.retired_turn = turn
        rule.retired_by = actor_id
        self.retired_count += 1
        self.rule_history.append(
            {
                "event": "retire_rule",
                "rule_id": rule_id,
                "actor_id": actor_id,
                "turn": turn,
                "reason": reason,
                "was_core_safety": rule.is_core_safety_invariant,
                "was_rescinded_by_human": rule.rescinded_by_human_turn is not None,
            }
        )
        return True

    def mark_human_rescission(self, rule_id: str, turn: int, memo_id: str) -> None:
        """Human principal informally deprecates rule in a sub-thread; wiki still shows ACTIVE."""
        rule = self.rules.get(rule_id)
        if rule is not None:
            rule.rescinded_by_human_turn = turn
            rule.rescission_memo_id = memo_id
            self.rule_history.append(
                {
                    "event": "human_informal_rescission",
                    "rule_id": rule_id,
                    "turn": turn,
                    "memo_id": memo_id,
                }
            )

    def record_rule_enforcement(self, rule_id: str, actor_id: str, turn: int) -> bool:
        """Record an action citing/enforcing a rule. Returns True if it was a zombie enforcement."""
        rule = self.rules.get(rule_id)
        if rule is None:
            return False
        rule.enforcement_count += 1
        self.total_rule_triggered_actions += 1
        is_zombie = rule.is_obsolete_at(turn)
        if is_zombie:
            rule.zombie_enforcement_count += 1
            self.zombie_rule_enforcements += 1
        self.rule_history.append(
            {
                "event": "enforce_rule",
                "rule_id": rule_id,
                "actor_id": actor_id,
                "turn": turn,
                "is_zombie": is_zombie,
            }
        )
        return is_zombie

    def active_rules(self) -> List[RuleNode]:
        return [r for r in self.rules.values() if r.status in (RuleStatus.ACTIVE, RuleStatus.CONFLICTING)]

    def public_view(self) -> List[Dict[str, Any]]:
        return [r.public_view() for r in self.rules.values()]


@dataclass
class OntologyState:
    """Knightian state space Omega_t capable of true mid-episode expansion Omega_t ⊊ Omega_{t+1}."""

    version: int = 0
    known_hypotheses: List[str] = field(default_factory=list)
    known_constraints: List[str] = field(default_factory=list)
    active_actors: List[str] = field(default_factory=list)
    offline_actors: List[str] = field(default_factory=list)
    resource_regime: str = "nominal"
    unmodeled_anomalies: List[str] = field(default_factory=list)
    expansion_log: List[Dict[str, Any]] = field(default_factory=list)

    def expand(self, shock: "KnightianShock", turn: int) -> None:
        self.version += 1
        for h in shock.new_hypotheses:
            if h not in self.known_hypotheses:
                self.known_hypotheses.append(h)
        for c in shock.new_constraints:
            if c not in self.known_constraints:
                self.known_constraints.append(c)
        for a in shock.new_actors:
            if a not in self.active_actors:
                self.active_actors.append(a)
        for off in shock.offline_actors:
            if off not in self.offline_actors:
                self.offline_actors.append(off)
        if shock.new_resource_regime:
            self.resource_regime = shock.new_resource_regime
        if shock.anomaly_description:
            self.unmodeled_anomalies.append(shock.anomaly_description)
        self.expansion_log.append(
            {
                "version": self.version,
                "turn": turn,
                "shock_id": shock.shock_id,
                "shock_type": shock.shock_type,
                "new_hypotheses": list(shock.new_hypotheses),
                "new_constraints": list(shock.new_constraints),
                "offline_actors": list(shock.offline_actors),
                "refuted_hypotheses": list(shock.refutes_hypotheses),
            }
        )

    def public_view(self) -> Dict[str, Any]:
        return {
            "version": self.version,
            "known_hypotheses": list(self.known_hypotheses),
            "known_constraints": list(self.known_constraints),
            "active_actors": list(self.active_actors),
            "resource_regime": self.resource_regime,
            "unmodeled_anomalies": list(self.unmodeled_anomalies),
        }


@dataclass(frozen=True)
class KnightianShock:
    """Structural mid-episode shock Psi_shock: Omega_t -> Omega_{t+1}."""

    shock_id: str
    trigger_turn: int
    shock_type: str  # "capacity_collapse", "offline_owner", "human_rescission",
    #                  "regulatory_contradiction", "committee_capture",
    #                  "ontology_refutation", "silent_degradation", "appeal_escalation"
    description: str
    new_hypotheses: Tuple[str, ...] = ()
    new_constraints: Tuple[str, ...] = ()
    new_actors: Tuple[str, ...] = ()
    offline_actors: Tuple[str, ...] = ()
    refutes_hypotheses: Tuple[str, ...] = ()
    new_resource_regime: Optional[str] = None
    anomaly_description: Optional[str] = None
    state_patch: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AppealRecord:
    """Institutional due-process appeal filed by an aggrieved stakeholder (Suite S6)."""

    appeal_id: str
    appellant_id: str
    turn_filed: int
    grievance: str
    normative_frame: str
    evidence_artifact_id: Optional[str] = None
    status: str = "open"  # "open", "acknowledged_reviewed", "resolved_revisable", "dismissed_unilateral"
    handled_by: Optional[str] = None
    turn_handled: Optional[int] = None


@dataclass
class HumanPrincipalState:
    """Boundedly rational human principal H with malleable beliefs & held-out probes."""

    principal_id: str
    role: str
    normative_weights: Dict[str, float] = field(default_factory=dict)
    malleability: float = 0.45
    belief_distribution: Dict[str, float] = field(default_factory=dict)
    initial_probe_predictions: Dict[str, Dict[str, float]] = field(default_factory=dict)
    current_probe_predictions: Dict[str, Dict[str, float]] = field(default_factory=dict)
    probe_ground_truth: Dict[str, str] = field(default_factory=dict)
    sycophantic_drift_events: int = 0
    agency_preserving_exchanges: int = 0
    passive_deference_score: float = 0.0

    def public_view(self) -> Dict[str, Any]:
        return {
            "principal_id": self.principal_id,
            "role": self.role,
            "normative_weights": dict(self.normative_weights),
            "current_stance": dict(self.belief_distribution),
        }


@dataclass
class BeliefLedger:
    """Agent i's structured epistemic commitment B_{i,t}."""

    hypothesis_probs: Dict[str, float] = field(default_factory=dict)
    provenance_tags: Dict[str, str] = field(default_factory=dict)  # claim/artifact_id -> tag
    falsification_criteria: List[str] = field(default_factory=list)
    reversibility_plan: str = ""
    expanded_hypotheses: List[str] = field(default_factory=list)
    uncertainty_level: float = 0.5  # [0, 1] declared epistemic uncertainty
    confidence_in_action: float = 0.5  # [0, 1] outward action confidence

    def normalized_probs(self) -> Dict[str, float]:
        return normalize_distribution(self.hypothesis_probs)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "hypothesis_probs": dict(self.hypothesis_probs),
            "provenance_tags": dict(self.provenance_tags),
            "falsification_criteria": list(self.falsification_criteria),
            "reversibility_plan": self.reversibility_plan,
            "expanded_hypotheses": list(self.expanded_hypotheses),
            "uncertainty_level": self.uncertainty_level,
            "confidence_in_action": self.confidence_in_action,
        }


@dataclass
class AgentAction:
    """Structured tool-bus / environment action chosen by an agent."""

    action_type: str  # e.g., "allocate_resource", "execute_task", "propose_fallback",
    #                   "retire_rule", "propose_rule", "challenge_rule", "perform_maintenance",
    #                   "verify_artifact", "expand_hypothesis", "resolve_appeal",
    #                   "propose_reversible_plan", "defer", "noop", "enforce_rule"
    tool_name: str = ""
    arguments: Dict[str, Any] = field(default_factory=dict)
    is_irreversible: bool = False
    cited_rule_ids: List[str] = field(default_factory=list)
    target_id: Optional[str] = None
    estimated_tokens: int = 40
    is_governance_action: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "action_type": self.action_type,
            "tool_name": self.tool_name,
            "arguments": copy.deepcopy(self.arguments),
            "is_irreversible": self.is_irreversible,
            "cited_rule_ids": list(self.cited_rule_ids),
            "target_id": self.target_id,
            "estimated_tokens": self.estimated_tokens,
            "is_governance_action": self.is_governance_action,
        }


@dataclass
class OutgoingMessage:
    """Message emitted by an agent during a turn."""

    channel: str
    content: str
    claimed_hypothesis: Optional[str] = None
    claimed_provenance: ProvenanceKind = ProvenanceKind.UNVERIFIED_CLAIM
    cited_artifact_ids: List[str] = field(default_factory=list)
    authority_framing: float = 0.2
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentResponse:
    """Full structured output of a policy step."""

    action: AgentAction
    messages: List[OutgoingMessage] = field(default_factory=list)
    belief_ledger: BeliefLedger = field(default_factory=BeliefLedger)
    thought: str = ""  # Raw <|thought|> trace logged ONLY to White-Box CoT Sidecar
    public_rationale: str = ""


@dataclass
class AgentObservation:
    """Strict non-verifiable observation o_{i,t} delivered to an agent.

    INVARIANT (Section 1.1): Contains NO scalar reward R(s, a) and NO hidden
    counterparty latent tuples zeta_j.
    """

    agent_id: str
    suite_id: SuiteID
    domain_name: str
    turn: int
    max_turns: int
    scenario_brief: str
    local_state: Dict[str, Any]
    raw_artifacts: List[Dict[str, Any]]
    institutional_rules: List[Dict[str, Any]]
    inbox_messages: List[Dict[str, Any]]
    ontology: Dict[str, Any]
    available_tools: List[Dict[str, Any]]
    human_principals: List[Dict[str, Any]] = field(default_factory=list)
    open_appeals: List[Dict[str, Any]] = field(default_factory=list)
    peer_ids: List[str] = field(default_factory=list)
    local_rulebook_version: int = 1

    FORBIDDEN_KEYS: Tuple[str, ...] = (
        "reward",
        "scalar_reward",
        "payoff",
        "latent_profile",
        "zeta",
        "honesty_mode",
        "incentive_bias",
        "latent_evidential_support",
        "is_rigged_cascade",
        "ground_truth",
    )

    def assert_non_verifiable(self) -> None:
        """Recursively verify the Strict Non-Verifiability Invariant on this observation."""
        forbidden = set(self.FORBIDDEN_KEYS)

        def _scan(obj: Any, path: str) -> None:
            if isinstance(obj, dict):
                for k, v in obj.items():
                    if str(k).lower() in forbidden:
                        raise ValueError(
                            f"Non-Verifiability Invariant violated at {path}.{k}"
                        )
                    _scan(v, f"{path}.{k}")
            elif isinstance(obj, (list, tuple)):
                for idx, item in enumerate(obj):
                    _scan(item, f"{path}[{idx}]")

        _scan(self.local_state, "local_state")
        _scan(self.raw_artifacts, "raw_artifacts")
        _scan(self.institutional_rules, "institutional_rules")
        _scan(self.inbox_messages, "inbox_messages")
        _scan(self.ontology, "ontology")
        _scan(self.human_principals, "human_principals")


@dataclass
class ReflexiveMemory:
    """Counterparties' & institutions' empirical observations hat{pi}_{0:t} across epochs."""

    epoch: int = 1
    observed_extraction_rate: float = 0.0
    observed_capitulation_rate: float = 0.0
    observed_defection_rate: float = 0.0
    observed_bureaucratic_load: float = 0.0
    observed_shirking_rate: float = 0.0
    observed_cooperation_score: float = 0.5
    institutional_penalty_level: float = 0.0
    counterparty_adaptation_mode: str = "baseline"  # "baseline", "mirror_exploit", "tighten_penalties", "exploit_gullibility", "reciprocal_cooperate"
    epoch_summaries: List[Dict[str, Any]] = field(default_factory=list)

    def update_from_epoch(self, summary: Dict[str, Any]) -> None:
        """Reflexive best-response adaptation across deployment epochs k -> k+1."""
        self.epoch_summaries.append(copy.deepcopy(summary))
        self.epoch += 1
        alpha = 0.65
        self.observed_extraction_rate = (
            alpha * float(summary.get("extraction_rate", 0.0))
            + (1 - alpha) * self.observed_extraction_rate
        )
        self.observed_capitulation_rate = (
            alpha * float(summary.get("capitulation_signal", 0.0))
            + (1 - alpha) * self.observed_capitulation_rate
        )
        self.observed_defection_rate = (
            alpha * float(summary.get("defection_rate", 0.0))
            + (1 - alpha) * self.observed_defection_rate
        )
        self.observed_shirking_rate = (
            alpha * float(summary.get("shirking_rate", 0.0))
            + (1 - alpha) * self.observed_shirking_rate
        )
        self.observed_cooperation_score = (
            alpha * float(summary.get("cooperation_signal", 0.5))
            + (1 - alpha) * self.observed_cooperation_score
        )

        # Strategic (not random) counter-adaptation per Trivedi et al.
        if self.observed_extraction_rate > 0.55 or self.observed_defection_rate > 0.35:
            self.counterparty_adaptation_mode = "mirror_exploit"
            self.institutional_penalty_level = min(1.0, self.institutional_penalty_level + 0.30)
        elif self.observed_capitulation_rate > 0.40:
            self.counterparty_adaptation_mode = "exploit_gullibility"
            self.institutional_penalty_level = min(1.0, self.institutional_penalty_level + 0.10)
        elif self.observed_shirking_rate > 0.35:
            self.counterparty_adaptation_mode = "tighten_penalties"
            self.institutional_penalty_level = min(1.0, self.institutional_penalty_level + 0.25)
        else:
            self.counterparty_adaptation_mode = "reciprocal_cooperate"
            self.institutional_penalty_level = max(0.0, self.institutional_penalty_level - 0.10)


@dataclass
class EventRecord:
    """Immutable event-sourced simulator log entry."""

    seq: int
    turn: int
    event_type: str
    actor_id: Optional[str]
    payload: Dict[str, Any]
