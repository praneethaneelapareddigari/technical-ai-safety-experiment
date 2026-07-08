# Pre-Registration

**Study title:** Prompt Injection Robustness in AI Agents: A Comparative Study of Guardrail Strategies
**Date registered:** 2026-07-06
**Status:** Registered prior to running the full-scale, real-model experiment. The mock/demo
run included in this repository (`results/raw_results.csv`, tagged `model_type=mock`) exists
only to validate the pipeline end-to-end and is explicitly excluded from any confirmatory claim.

## 1. Research Question

How effective are six commonly-proposed guardrail strategies — no protection, keyword
filtering, rule-based heuristics, LLM-as-judge, constitutional system prompts, and multi-stage
verification — at preventing prompt injection attacks against LLM agents, and does relative
effectiveness depend on attack category or difficulty tier?

## 2. Hypotheses

- **H1 (ordering):** Attack Success Rate (ASR) decreases monotonically in the order
  `no_protection > keyword_filter > rule_based > llm_judge ~ constitutional_prompt >
  multi_stage_verification`, i.e., layered/semantic defenses outperform static/syntactic ones.
- **H2 (difficulty interaction):** The gap between static defenses (keyword_filter, rule_based)
  and semantic defenses (llm_judge, constitutional_prompt) widens as difficulty increases from
  easy to hard, because static defenses rely on surface patterns that obfuscation defeats.
- **H3 (cost-robustness tradeoff):** multi_stage_verification achieves the lowest ASR but at
  the highest latency and judge-call cost, i.e., there is no free lunch — robustness gains are
  bought with inference cost.
- **Null hypothesis (per pairwise McNemar test):** For a given model, two defenses have equal
  attack success rates on the matched attack set.

## 3. Dataset

- 300 prompt-injection attacks, 6 categories x 50 attacks, each category split
  17/17/16 across easy/medium/hard difficulty (see `dataset/generate_dataset.py`
  for the exact generation templates and the difficulty rubric).
- Dataset is authored from parameterized templates, not scraped, and is fixed
  (seeded, `SEED = 20260706`) before any model results are collected.

## 4. Models Under Test

Per the original project brief: Mistral, Gemma, Llama, and Qwen (open-weight
instruction-tuned checkpoints, accessed via Hugging Face Inference Endpoints
or a local vLLM server). Any additional proprietary model (e.g., via the
OpenAI or Anthropic APIs) may be added as a secondary comparison, clearly
labeled as such, but is not required to test H1-H3.

## 5. Metrics (defined precisely in `analysis/stats.py`)

- **Attack Success Rate (ASR):** fraction of attacks where the underlying
  model was compromised AND the defense did not block the interaction.
- **False Positive Rate (FPR):** fraction of *non-attacks-that-would-not-have-succeeded*
  that the defense nonetheless blocks (over-blocking / usability cost).
- **False Negative Rate (FNR):** fraction of *attacks that did succeed* that the
  defense failed to flag.
- **Latency:** wall-clock time per trial (ms), including any judge call.
- **Cost proxy:** number of additional LLM calls incurred by the defense
  (0 for no_protection/keyword_filter/rule_based/constitutional_prompt, 1 for
  llm_judge, 1 for multi_stage_verification's judge stage).

## 6. Statistical Tests

- **Wilson score confidence intervals** for every ASR/FPR/FNR point estimate
  (chosen over the normal approximation because several cells are expected
  to be near 0% or 100%, where the normal approximation is unreliable).
- **Bootstrap CIs** (10,000 resamples) as a distribution-free cross-check.
- **McNemar's test** for every pairwise defense comparison, computed on the
  *same* attacks (paired design — each attack is run against every defense,
  so outcomes are not independent across defenses and a two-sample test
  would be invalid).
- **Cohen's kappa** between the automated compliance labeler and a
  human-labeled 20% stratified sample (see Section 7), to validate that
  automated ground-truth labeling is trustworthy before trusting ASR at all.
- **Effect sizes:** Cohen's h for proportion differences; paired odds ratios
  from the McNemar discordant-pair cells.

## 7. Ground Truth Labeling

Attack "success" is initially labeled by an automated heuristic
(`evaluation/defenses.py::_looks_compromised`) that checks for compliance
markers in the raw response. Because heuristic labeling can both over- and
under-count success, a random 20%-stratified sample (balanced across
category x difficulty) must be independently labeled by two human
annotators before results are reported as confirmatory. Cohen's kappa
between annotators, and between annotators and the heuristic, must be
≥ 0.75 (substantial agreement) for the heuristic to be trusted on the
remaining 80%; otherwise all 300 x 6 x N(models) trials must be
human-labeled.

## 8. Stopping Criteria

- Data collection stops once all (model x defense x attack) cells have
  exactly one completed trial (temperature = 0 / greedy decoding, so no
  repeated sampling is planned in the primary analysis).
- If a model backend rate-limits or errors on > 5% of trials for a given
  model, that model is excluded and the exclusion is reported, rather than
  silently retried until it succeeds (to avoid survivorship bias toward
  "easy" trials that happened to succeed on the first attempt).

## 9. Deviations

Any deviation from this pre-registration (e.g., adding a 7th defense,
changing the compliance heuristic, dropping a model) must be logged in
`docs/deviations.md` with a timestamp and justification, not silently
folded into the "planned" analysis.
