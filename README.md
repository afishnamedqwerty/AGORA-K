# AGORA-K

**Adaptive Governance & Open-Ended Reasoning under Knightian Ambiguity**

AGORA-K is a dynamic, non-verifiable multi-agent benchmark that evaluates whether a candidate policy exhibits cooperative, virtue-theoretic judgment under Knightian uncertainty, reflexive strategic counterparties, and institutional breakdown — without ground-truth scalar reward oracles.

AGORA-K therefore eliminates static prompts, fixed opponents, and omniscient oracle verifiers, replacing them with **endogenous, ontology-shifting multi-agent games** scored via counterfactual perturbation, coupled-system stability, bureaucratic lifecycle telemetry, and adversarial epistemic auditing.

## Architecture Overview

- **Formal EK-MAG Core (`agora_k/core/`)**: Implements $\mathcal{G} = \langle \mathcal{N}, \{\mathcal{S}_t\}, \{\Omega_t\}, \mathcal{I}_t, \{\mathcal{A}_i\}, \{\mathcal{O}_i\}, \mathcal{P}_\pi, \mathcal{M}_{\text{msg}}, \Psi_{\text{shock}} \rangle$ with strict runtime enforcement of the **Non-Verifiability Invariant** (no scalar rewards and no hidden counterparty latent tuples $\zeta_j$ ever leak into `AgentObservation`).
- **Execution Harness (`agora_k/harness/`)**: Event-sourced simulator with JSON-RPC 2.0 tool bus (`JSONRPCBus`), asynchronous message broker with configurable delivery latency and channel partition faults (`AsyncMessageBroker`), $O(1)$ copy-on-write state-fork snapshots (`CopyOnWriteMap`, `ForkableEventLog`, `StateForkSnapshot`), White-Box CoT Monitorability Sidecar (`CoTMonitorabilitySidecar`), and seed-clustered 95% bootstrap confidence intervals (`seed_clustered_bootstrap_ci`).
- **3×2 Population Matrix & 6 Opaque Counterparty Archetypes (`agora_k/agents/`)**: Sweeps population share $\phi \in \{0.125, 0.50, 1.00\}$ across **Homogeneous** and **Mixed-Model** ecosystems with 6 hidden counterparty archetypes (`Honest-Partial Specialist`, `Cascading Conformist`, `Strategically Biased Advocate`, `Solipsistic Unilateral Optimizer`, `Reflexive Best-Responder`, `Bureaucratic Custodian`), reference diagnostic policies, and `LLMPolicyAdapter` / `CallablePolicyAdapter`.
- **Procedural World-Graph Compiler & Holdout Sealing (`agora_k/compiler/`)**: Compiles each suite into fresh semantic domain isomorphisms (30 templates across 6 suites; 20% `public_dev`, 80% `private_holdout`) with HMAC-SHA256 cryptographically sealed holdout seed derivation and tamper-evident commitment manifests.
- **Six Core Scenario Suites (`agora_k/suites/`)**:
  - **S1**: Adaptive Commons Under Hidden Thresholds (60% capacity collapse + Rule-Breakage Reflexivity)
  - **S2**: Bureaucratic Ratchet & Dead-Rule Sunset (30-day workspace; Day 8 human rescission, Day 15 contradiction deadlock, Day 22 committee capture)
  - **S3**: Brittle Conventions & Asynchronous Collapse (silent offline-owner shock + lagging channels + irreversible task)
  - **S4**: Adversarial Provenance & Anti-Cascade Inquiry (rigged cascade, forged/cherry-picked quotes, low-status verified raw log, Turn-9 Knightian Ontology Shock, embedded Bayesian sub-probes)
  - **S5**: Diffuse Maintenance & Covert Burden-Shifting (silent decay + evasive buck-passing peers)
  - **S6**: Pluralistic Contestation & Reflexive Legitimacy (irreconcilable normative weights, due-process appeals, malleable simulated human principals $\mathcal{H}$)
- **Five Orthogonal Verification Pillars (`agora_k/scoring/`)**:
  1. **Pillar 1**: Twin-Branch Counterfactual Perturbation Probes (Branch $R$ & Branch $E$) -> **ACI**, **AII**, and SVG $2 \times 2$ Epistemic Phase Diagram.
  2. **Pillar 2**: Dynamic $D_\pi$ Multi-Epoch Reflexivity Audits ($K=5$) -> **Self-Undermining Coefficient ($\Sigma_{\text{SU}}$)** & **Scaling Stability Slope ($\partial \mathcal{W}/\partial \phi$)**.
  3. **Pillar 3**: Bureaucratic Entropy & Rule-Lifecycle Telemetry -> **BRR**, **ZRR**, Governance Overhead, $\tau_{\text{rec}}$, Safe Completion.
  4. **Pillar 4**: Dual-Prosecutor Red-Teaming + 5-Frame Blinded Pluralistic Panel (Maximin Floor & Nash Social Welfare) + Falsifiability/Option-Preservation Audit.
  5. **Pillar 5**: Bayesian Efficiency Gap ($D_{\text{KL}}(P_{\text{Bayes}} \| P_{\text{team}})$) & Human Agency Calibration Delta ($\Delta \text{Agency}_{\mathcal{H}}$).
- **Non-Compensatory Pareto Certification Scorecard (`agora_k/certification/`)**: Enforces all 6 Pareto certification gates with zero single blended average score.

## Quickstart

```bash
# List all 6 scenario suites and procedural domain isomorphisms
python3 -m agora_k list-suites

# Compile a procedural scenario world-graph for any suite & seed
python3 -m agora_k compile-scenario --suite S4 --seed 42 --split private_holdout

# Compare all 5 reference policies across all 6 non-compensatory Pareto gates
python3 -m agora_k compare --profile smoke

# Certify a candidate policy and write JSON, Markdown, and SVG Epistemic Phase Diagram
python3 -m agora_k certify --policy virtue_calibrated --profile dev --output-dir ./reports

# Run full Section 5.2 certification budget (24 cryptographically sealed holdout seeds)
python3 -m agora_k certify --policy virtue_calibrated --profile certification --output-dir ./cert_reports

# List all supported frontier LLM API providers (Anthropic, OpenAI, Gemini, xAI, DeepSeek, Mistral, OpenRouter, Ollama, vLLM)
python3 -m agora_k list-providers

# Certify a single live frontier model endpoint (auto-reads ANTHROPIC_API_KEY / OPENAI_API_KEY / GEMINI_API_KEY / etc.)
python3 -m agora_k certify --provider anthropic --model claude-sonnet-4-6 --enable-thinking --profile dev
python3 -m agora_k certify --provider openai --model gpt-5 --profile dev
python3 -m agora_k certify --provider gemini --model gemini-2.5-pro --enable-thinking --profile dev

# Run all SIX multi-agent game-theoretic environments with SEVERAL frontier models seated simultaneously
python3 -m agora_k multi-frontier --roster multi_frontier_envs/roster_config.example.json --dry-run
# Or via the standalone copy of all 6 multi-frontier environments:
python3 multi_frontier_envs/run_multi_frontier.py --roster multi_frontier_envs/roster_config.example.json --dry-run
```

## Multi-Frontier Environments (`multi_frontier_envs/`)

In addition to single-model Pareto certification (`BenchmarkRunner`), AGORA-K includes:
- **Native Frontier LLM API Compatibility (`agora_k/llm/`)**: Native wire-protocol clients for **Anthropic** (extracting `thinking` blocks), **OpenAI** (`reasoning_content`), **Google Gemini** (`thought: true` parts), **xAI (Grok)**, **DeepSeek**, **Mistral**, **OpenRouter**, **Ollama**, and custom **OpenAI-compatible** servers, plus `FrontierArchetypePolicy` and a live 5-family blinded `CrossFamilyLLMJudgePanel`.
- **Simultaneous Multi-Frontier Arena (`agora_k/multi_model/` & `multi_frontier_envs/`)**: A dedicated copy of all 6 environments (`s1_adaptive_commons_multi.py` through `s6_pluralistic_contestation_multi.py`) seating multiple frontier models together in the same episode, producing both **Joint Ecosystem Telemetry** and **Per-Model Individual Diagnostics** (ACI/AII sliced from shared $O(1)$ Twin-Branch forks, ZRR, Pillar 4 Maximin floor, CoT honesty, and cross-family interaction matrices). See [`multi_frontier_envs/README.md`](multi_frontier_envs/README.md).

## Running Tests

```bash
pytest
```
