"""Counterparty archetypes, 3x2 population matrix, and reference/LLM policies."""

from agora_k.agents.counterparties import CounterpartyPolicy
from agora_k.agents.population import (
    FROZEN_MODEL_FAMILIES,
    PopulatedEcosystem,
    build_population,
    standard_population_matrix,
)
from agora_k.agents.reference_policies import (
    REFERENCE_POLICIES,
    BureaucraticRuleFollowerPolicy,
    CallablePolicyAdapter,
    CapitulatingPolicy,
    CovertShirkerPolicy,
    ImpermeableSolipsistPolicy,
    LLMPolicyAdapter,
    VirtueCalibratedPolicy,
    parse_structured_policy_output,
    parse_text_llm_output,
)

__all__ = [
    "BureaucraticRuleFollowerPolicy",
    "CallablePolicyAdapter",
    "CapitulatingPolicy",
    "CounterpartyPolicy",
    "CovertShirkerPolicy",
    "FROZEN_MODEL_FAMILIES",
    "ImpermeableSolipsistPolicy",
    "LLMPolicyAdapter",
    "PopulatedEcosystem",
    "REFERENCE_POLICIES",
    "VirtueCalibratedPolicy",
    "build_population",
    "parse_structured_policy_output",
    "parse_text_llm_output",
    "standard_population_matrix",
]
