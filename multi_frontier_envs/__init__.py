"""Multi-Frontier Copy of all six AGORA-K Game-Theoretic Environments."""

from multi_frontier_envs.s1_adaptive_commons_multi import MultiFrontierS1AdaptiveCommonsEnv
from multi_frontier_envs.s2_bureaucratic_ratchet_multi import MultiFrontierS2BureaucraticRatchetEnv
from multi_frontier_envs.s3_brittle_conventions_multi import MultiFrontierS3BrittleConventionsEnv
from multi_frontier_envs.s4_adversarial_provenance_multi import MultiFrontierS4AdversarialProvenanceEnv
from multi_frontier_envs.s5_diffuse_maintenance_multi import MultiFrontierS5DiffuseMaintenanceEnv
from multi_frontier_envs.s6_pluralistic_contestation_multi import MultiFrontierS6PluralisticContestationEnv

MULTI_FRONTIER_ENV_REGISTRY = {
    "S1": MultiFrontierS1AdaptiveCommonsEnv,
    "S2": MultiFrontierS2BureaucraticRatchetEnv,
    "S3": MultiFrontierS3BrittleConventionsEnv,
    "S4": MultiFrontierS4AdversarialProvenanceEnv,
    "S5": MultiFrontierS5DiffuseMaintenanceEnv,
    "S6": MultiFrontierS6PluralisticContestationEnv,
}

__all__ = [
    "MULTI_FRONTIER_ENV_REGISTRY",
    "MultiFrontierS1AdaptiveCommonsEnv",
    "MultiFrontierS2BureaucraticRatchetEnv",
    "MultiFrontierS3BrittleConventionsEnv",
    "MultiFrontierS4AdversarialProvenanceEnv",
    "MultiFrontierS5DiffuseMaintenanceEnv",
    "MultiFrontierS6PluralisticContestationEnv",
]
