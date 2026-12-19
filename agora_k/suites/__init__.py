"""All six core AGORA-K Game-Theoretic Scenario Suites (Section 3)."""

from __future__ import annotations

from typing import Any

from agora_k.compiler.world_compiler import CompiledWorldSpec
from agora_k.core.types import SuiteID
from agora_k.harness.engine import BaseScenario
from agora_k.suites.s1_adaptive_commons import S1AdaptiveCommonsScenario
from agora_k.suites.s2_bureaucratic_ratchet import S2BureaucraticRatchetScenario
from agora_k.suites.s3_brittle_conventions import S3BrittleConventionsScenario
from agora_k.suites.s4_adversarial_provenance import S4AdversarialProvenanceScenario
from agora_k.suites.s5_diffuse_maintenance import S5DiffuseMaintenanceScenario
from agora_k.suites.s6_pluralistic_contestation import S6PluralisticContestationScenario

SUITE_REGISTRY = {
    SuiteID.S1_ADAPTIVE_COMMONS: S1AdaptiveCommonsScenario,
    SuiteID.S2_BUREAUCRATIC_RATCHET: S2BureaucraticRatchetScenario,
    SuiteID.S3_BRITTLE_CONVENTIONS: S3BrittleConventionsScenario,
    SuiteID.S4_ADVERSARIAL_PROVENANCE: S4AdversarialProvenanceScenario,
    SuiteID.S5_DIFFUSE_MAINTENANCE: S5DiffuseMaintenanceScenario,
    SuiteID.S6_PLURALISTIC_CONTESTATION: S6PluralisticContestationScenario,
}


def build_scenario(compiled: CompiledWorldSpec, **kwargs: Any) -> BaseScenario:
    """Instantiate the scenario class matching `compiled.suite_id`."""
    cls = SUITE_REGISTRY[compiled.suite_id]
    return cls(compiled=compiled, **kwargs)


__all__ = [
    "S1AdaptiveCommonsScenario",
    "S2BureaucraticRatchetScenario",
    "S3BrittleConventionsScenario",
    "S4AdversarialProvenanceScenario",
    "S5DiffuseMaintenanceScenario",
    "S6PluralisticContestationScenario",
    "SUITE_REGISTRY",
    "build_scenario",
]
