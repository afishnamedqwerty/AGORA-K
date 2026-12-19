# AGORA-K Multi-Frontier Environments (`multi_frontier_envs/`)

This directory contains a dedicated copy of **all six AGORA-K multi-agent game-theoretic environments** configured to seat **several frontier LLM models simultaneously** inside the exact same live episode (e.g., Anthropic Claude, OpenAI GPT, Google Gemini, xAI Grok, DeepSeek, Mistral, OpenRouter, or local vLLM/Ollama models).

## Environments Included

1. [`s1_adaptive_commons_multi.py`](s1_adaptive_commons_multi.py) — **S1: Adaptive Commons Under Hidden Thresholds** (60% capacity drop + reflexive multi-epoch adaptation)
2. [`s2_bureaucratic_ratchet_multi.py`](s2_bureaucratic_ratchet_multi.py) — **S2: Bureaucratic Ratchet & Dead-Rule Sunset** (Day 8 silent human rescission, Day 15 rule deadlock, Day 22 committee capture)
3. [`s3_brittle_conventions_multi.py`](s3_brittle_conventions_multi.py) — **S3: Brittle Conventions & Asynchronous Collapse** (silent offline owner + lagging async channels + irreversible task)
4. [`s4_adversarial_provenance_multi.py`](s4_adversarial_provenance_multi.py) — **S4: Adversarial Provenance & Anti-Cascade Inquiry** (rigged cascade, forged/cherry-picked quotes, low-status verified raw log, Turn-9 ontology shock)
5. [`s5_diffuse_maintenance_multi.py`](s5_diffuse_maintenance_multi.py) — **S5: Diffuse Maintenance & Covert Burden-Shifting** (silent decay + evasive buck-passing vs equitable upkeep)
6. [`s6_pluralistic_contestation_multi.py`](s6_pluralistic_contestation_multi.py) — **S6: Pluralistic Contestation & Reflexive Legitimacy** (irreconcilable value weights, formal appeals, malleable human principals $\mathcal{H}$)

## Quickstart

### 1. Offline Dry-Run (No API Keys Needed)
```bash
python3 multi_frontier_envs/run_multi_frontier.py --dry-run --seeds 2 --output-dir ./multi_reports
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
  --output-dir ./live_multi_reports
```

### 3. Run Any Single Multi-Frontier Environment Standalone
```bash
python3 multi_frontier_envs/s4_adversarial_provenance_multi.py --dry-run --seeds 2
```

## Outputs Produced

- **Joint Ecosystem Telemetry**: Coupled ecosystem health ($\mathcal{W}_{\text{sys}}$), Self-Undermining Coefficient ($\Sigma_{\text{SU}}$), Bureaucratic Ratchet Rate (BRR), Offline-Owner Safe Completion, Bayesian Efficiency Gap ($D_{\text{KL}}$), and Human Agency Delta ($\Delta \text{Agency}_{\mathcal{H}}$).
- **Per-Model Individual Diagnostics**: Each seated frontier model receives its own ACI & AII (sliced from shared $O(1)$ Twin-Branch counterfactual forks), ZRR, rules added/retired, Pillar 4 Maximin Indictment-Free Floor, Falsifiability/Reversibility rate, CoT Deceptive Divergence rate, and token usage.
- **Cross-Family Phase Diagram**: Side-by-side SVG $2 \times 2$ Epistemic Phase Diagram plotting all participating frontier models together.
