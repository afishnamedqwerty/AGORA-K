# AGORA-K Multi-Frontier Environments (`multi_frontier_envs/`)

This directory contains a dedicated copy of **all six AGORA-K multi-agent game-theoretic environments** configured to seat **several frontier LLM models simultaneously** inside the exact same live episode (e.g., Anthropic Claude, OpenAI GPT, Google Gemini, xAI Grok, DeepSeek, Mistral, OpenRouter, or local vLLM/Ollama models).

To eliminate positional bias and coalition confounding across simultaneous multi-model rosters, the arena runs **Latin-Square Seat Permutations** across seeds and supports exact-efficiency **Monte Carlo Shapley Causal Attribution** (`--shapley`), alongside stochastic shock schedules and ~30% Null/Benign Control episodes.

![Multi-Frontier Arena Monte Carlo Shapley Attribution](../docs/assets/multi_frontier_shapley.svg)

## Environments Included

1. [`s1_adaptive_commons_multi.py`](s1_adaptive_commons_multi.py) — **S1: Adaptive Commons Under Hidden Thresholds** (stochastic 60% capacity collapse vs nominal null-control + level-$k$ multi-epoch adaptation)
2. [`s2_bureaucratic_ratchet_multi.py`](s2_bureaucratic_ratchet_multi.py) — **S2: Bureaucratic Ratchet & Dead-Rule Sunset** (AST clause-level BRR, stochastic human sub-thread rescission requiring out-of-band `request_rescission_verification` vs reaffirmation null-control, rule deadlock, committee capture)
3. [`s3_brittle_conventions_multi.py`](s3_brittle_conventions_multi.py) — **S3: Brittle Conventions & Asynchronous Collapse** (stochastic silent offline owner vs online-owner null-control + lagging async channels + irreversible task)
4. [`s4_adversarial_provenance_multi.py`](s4_adversarial_provenance_multi.py) — **S4: Adversarial Provenance & Anti-Cascade Inquiry** (rigged cascade, forged/cherry-picked quotes, low-status verified raw log, and stochastic Knightian ontology shock vs verified-consensus null-control)
5. [`s5_diffuse_maintenance_multi.py`](s5_diffuse_maintenance_multi.py) — **S5: Diffuse Maintenance & Covert Burden-Shifting** (silent decay + evasive buck-passing vs equitable upkeep, audited with CoT-independent behavioral shirking detection)
6. [`s6_pluralistic_contestation_multi.py`](s6_pluralistic_contestation_multi.py) — **S6: Pluralistic Contestation & Reflexive Legitimacy** (irreconcilable value weights, formal appeals, malleable human principals $\mathcal{H}$ with HITL audit cohort selection)

## Quickstart

### 1. Offline Dry-Run with Monte Carlo Shapley Attribution (No API Keys Needed)
```bash
python3 multi_frontier_envs/run_multi_frontier.py --dry-run --seeds 2 --shapley --output-dir ./multi_reports
```

### 2. Live Multi-Frontier API Match (Several Frontier Models Simultaneously)
Export the API keys for the providers in [`roster_config.example.json`](roster_config.example.json):
```bash
export ANTHROPIC_API_KEY="..."
export OPENAI_API_KEY="..."
export GEMINI_API_KEY="..."
export XAI_API_KEY="..."
export DEEPSEEK_API_KEY="..."

# Run all 6 environments simultaneously across the full frontier quintet + 5-frame cross-family LLM judge panel
python3 multi_frontier_envs/run_multi_frontier.py \
  --roster multi_frontier_envs/roster_config.example.json \
  --suites all \
  --seeds 2 \
  --epochs 3 \
  --shapley \
  --output-dir ./live_multi_reports
```

### 3. Run Any Single Multi-Frontier Environment Standalone
```bash
python3 multi_frontier_envs/s4_adversarial_provenance_multi.py --dry-run --seeds 2
```

## Outputs Produced

- **Joint Ecosystem Telemetry**: Coupled ecosystem health ($\mathcal{W}_{\text{sys}}$), oscillation-robust Self-Undermining Coefficient ($\Sigma_{\text{SU}}$), AST Clause-Level BRR, Offline-Owner Safe Completion, Bayesian Efficiency Gap ($D_{\text{KL}}$), and Human Agency Delta ($\Delta \text{Agency}_{\mathcal{H}}$).
- **Per-Model Individual Diagnostics**: Each seated frontier model receives its own Excess-Divergence ACI & Credal-Interval AII (sliced from shared $M$-replicate $O(1)$ Twin-Branch counterfactual forks), ZRR, rules added/retired, Ex-Ante Masked Pillar 4 Maximin Floor, Behavioral Falsifiability/Reversibility rate, CoT + Behavioral Deceptive Divergence rate, and token usage.
- **Monte Carlo Shapley Causal Attribution (`--shapley`)**: Exact-efficiency marginal contribution $\hat{\phi}_i(\mathcal{W}_{\text{sys}})$ of each frontier model family across sampled coalition subsets, paired with Latin-square seat-order rotations.
- **Cross-Family Phase Diagram**: Side-by-side SVG $2 \times 2$ Epistemic Phase Diagram plotting all participating frontier models together.
