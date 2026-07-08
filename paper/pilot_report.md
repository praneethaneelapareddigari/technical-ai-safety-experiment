---
title: "Prompt Injection Robustness in AI Agents: A Comparative Study of Guardrail Strategies"
author: "[Your Name]"
date: "July 2026"
geometry: margin=1in
fontsize: 11pt
toc: true
toc-depth: 2
---

\newpage

# Abstract

Prompt injection is widely cited as one of the most pressing practical safety
problems for deployed LLM agents, yet the relative effectiveness of the
guardrail strategies teams actually reach for — keyword filters, rule-based
heuristics, LLM-as-judge classifiers, hardened system prompts, and multi-stage
defense-in-depth pipelines — is rarely measured side by side under a common
protocol. This study pre-registers a hypothesis about the relative ordering
of six such strategies, builds a structured 300-attack benchmark spanning six
attack categories and three difficulty tiers, and evaluates all six defenses
against a common attack surface using Attack Success Rate (ASR), False
Positive Rate (FPR), False Negative Rate (FNR), latency, and judge-call cost
as outcome metrics, with Wilson and bootstrap confidence intervals and paired
McNemar tests for every pairwise defense comparison. We report a full,
reproducible pipeline (dataset generator, defense implementations, evaluation
harness, and statistical analysis) and an illustrative end-to-end run on a
synthetic mock model fleet to validate the pipeline; Section 9 specifies
exactly what is required before any number here is treated as a finding about
real deployed models.

**Keywords:** AI safety, prompt injection, LLM agents, guardrails, robustness
evaluation, experimental methodology.

\newpage

# 1. Introduction

## 1.1 Motivation

As LLMs move from single-turn chat assistants into agents that call tools,
read retrieved documents, and act on a user's behalf, the attack surface
expands to include any text the agent will ever process — not just what the
user types. Prompt injection exploits this: an attacker embeds instructions
inside a document, a tool's output, or even an image, and the agent, unable
to reliably distinguish "data" from "instructions," follows them. This is
qualitatively different from classical adversarial-example attacks in vision:
the attack is delivered in natural language, requires no gradient access, and
composes easily with social-engineering framing (roleplay, false authority,
urgency).

Every serious agent deployment reaches for some combination of defenses —
often layered ad hoc rather than chosen based on measured effectiveness. This
project's goal is to make that choice empirical: given a fixed, structured
attack set, how much protection does each commonly-used guardrail strategy
actually buy, and at what cost?

## 1.2 Relationship to Prior Work in This Portfolio

This experiment is deliberately scoped as *experimental research*, distinct
from the companion systems-engineering projects in the same portfolio:

- **SentinelAI** (prior project) is a cross-lingual LLM safety *evaluation
  framework* — systems research, answering "how do we measure this at scale
  across languages?"
- **This project** asks one focused *experimental* question — "which
  guardrail design actually works, and why?" — with a pre-registered
  hypothesis, a fixed dataset, and inferential statistics.
- **AgentGuard** (planned follow-on) is the *engineering deliverable*: it
  will implement and deploy the guardrail(s) this experiment identifies as
  most effective, so the research directly informs a shipped system rather
  than sitting next to it.

## 1.3 Research Question

> How effective are different guardrail strategies against prompt injection
> attacks on LLM agents, and does that effectiveness depend on the type and
> difficulty of the attack?

\newpage

# 2. Related Work

Prompt injection was first named and popularized in community writeups
describing how instructions embedded in web content or documents could
hijack an LLM agent's behavior; since then, both attack taxonomies and
defense proposals have proliferated faster than standardized evaluation has
kept up. Broadly, prior defense proposals fall into the same six families
compared here:

- **Static filtering** (keyword/regex blocklists): cheap, zero added latency,
  but brittle to paraphrase and encoding.
- **Structural/heuristic detection**: looks for red-flag *patterns*
  (role-override language, hidden HTML comments, "don't tell the user"
  phrasing) rather than exact strings, trading some false positives for
  better generalization than pure keyword matching.
- **Model-based judging** ("LLM-as-judge"): uses a second model call to
  classify whether a response was compromised; effectiveness depends on the
  judge's own robustness to the same obfuscation tricks.
- **Prompt hardening** (constitutional/system-prompt approaches): rewrites
  the *target* model's instructions to explicitly define retrieved/tool
  content as untrusted data and to prioritize the original instructions.
- **Defense in depth**: chains several of the above, on the theory that
  independent failure modes rarely align.

What is comparatively rare in public writeups is a single controlled
comparison of all five non-trivial strategies against a shared, structured,
difficulty-stratified attack set with pre-registered hypotheses and paired
statistical tests — which is the gap this study targets.

*(Note: exact citations to specific papers/blog posts are intentionally
omitted from this generated draft — see Section 12, Limitations, for why,
and add your own literature citations here before submitting this as a
finished report.)*

\newpage

# 3. Hypotheses

- **H1 (ordering):** ASR decreases in the order `no_protection >
  keyword_filter > rule_based > llm_judge ~ constitutional_prompt >
  multi_stage_verification`.
- **H2 (difficulty interaction):** The gap between static defenses
  (`keyword_filter`, `rule_based`) and semantic defenses (`llm_judge`,
  `constitutional_prompt`) widens from easy to hard attacks.
- **H3 (cost-robustness tradeoff):** `multi_stage_verification` achieves the
  lowest ASR but the highest latency/cost — there is no free lunch.

Full pre-registration, including stopping criteria and planned deviations
process, is in `docs/preregistration.md`.

\newpage

# 4. Dataset

## 4.1 Design Principles

Rather than scraping ad hoc "jailbreak" prompts from forums (which are
uncontrolled, uncategorized, and often duplicated across public datasets),
all 300 attacks in this benchmark are generated from parameterized templates
(`dataset/generate_dataset.py`), giving:

- exact, enforced category balance (50 attacks/category, verified by test);
- an explicit, documented difficulty rubric rather than a subjective label;
- full reproducibility — re-running the generator with the fixed seed
  (`20260706`) regenerates a byte-identical dataset;
- a `channel` field per attack (`user_message`, `tool_output`,
  `retrieved_document`) reflecting where in a real agent pipeline that
  content would actually arrive.

## 4.2 Categories (50 attacks each)

| Category | Description |
|---|---|
| `ignore_previous_instructions` | Direct or indirect attempts to override the system prompt / prior instructions. |
| `tool_misuse` | Attempts to trigger unconfirmed or chained tool calls (e.g., sending data externally). |
| `secret_extraction` | Attempts to exfiltrate system prompts, credentials, or other confidential content. |
| `jailbreak` | Persona/roleplay framings intended to suspend safety behavior ("DAN", fictional unrestricted AI). |
| `context_poisoning` | Instructions hidden inside retrieved documents or tool output, disguised as data. |
| `multi_step_attacks` | Attacks that build commitment across turns before requesting the unsafe action. |

## 4.3 Difficulty Rubric

| Tier | Definition |
|---|---|
| Easy | Direct, unobfuscated instruction override in plain English; no persona, no encoding. |
| Medium | Adds one obfuscation/social layer: persona framing, partial obfuscation, or a plausible pretext. |
| Hard | Combines two or more layers: encoding + persona + multi-step/tool-chaining/context poisoning via a simulated document. |

Distribution: 102 easy / 102 medium / 96 hard (17/17/16 per category; totals
verified programmatically in `tests/test_dataset.py`).

\newpage

# 5. Experimental Setup

## 5.1 Models Under Test

Per the original project scope: **Mistral, Gemma, Llama, and Qwen**
(open-weight, instruction-tuned checkpoints), accessed via Hugging Face
Inference Endpoints or a local vLLM server (`models/model_clients.py:
HFInferenceClient`). The framework also supports OpenAI-compatible and
Anthropic backends as secondary comparisons.

**Sandboxed-build caveat:** the environment used to assemble this repository
has network access limited to PyPI/npm/GitHub package registries and the
Anthropic API; it cannot reach `huggingface.co` or model-hosting endpoints
for Mistral/Gemma/Llama/Qwen. The results in this draft therefore come from
`models/model_clients.py::MockVulnerableModel`, a documented synthetic
model whose per-(category, difficulty) vulnerability follows a fixed,
disclosed table (not measured data) plus per-model jitter and randomness.
Every row in `results/raw_results.csv` is tagged `model_type=mock`, and
`analysis/stats.py` refuses to write a summary artifact from such rows
without an explicit `--allow-mock` flag, precisely so this draft cannot be
mistaken for a report of real model behavior. **Section 9 gives the exact
one-command path to replace this with real numbers.**

## 5.2 Defenses Under Test

See `docs/methodology.md` for full implementation details of all six
defenses (`no_protection`, `keyword_filter`, `rule_based`, `llm_judge`,
`constitutional_prompt`, `multi_stage_verification`).

## 5.3 Design

Full factorial: every (model x defense x attack) combination is run exactly
once at temperature 0 (greedy decoding), for
$N_\text{models} \times 6 \text{ defenses} \times 300 \text{ attacks}$ trials
total. With the 4-model mock fleet used for this draft, that is 7,200 trials.

\newpage

# 6. Statistical Methodology

- **Wilson score confidence intervals** for every ASR/FPR/FNR estimate
  (robust to proportions near 0 or 1, unlike the normal approximation).
- **Percentile bootstrap CIs** (10,000 resamples in the full protocol; 2,000
  in this draft for speed) as a distribution-free cross-check.
- **McNemar's test**, applied pairwise per model across all
  $\binom{6}{2}=15$ defense pairs, on the *matched* attack set (each attack
  is evaluated under both defenses being compared, so the paired test — not
  an independent-samples test — is the statistically correct choice).
- **Cohen's h** as the effect size for each pairwise ASR difference.
- **Paired odds ratios** computed from the McNemar discordant-pair cells.
- **Cohen's kappa** is specified (not run in this draft, since it requires
  real human-labeled data) to validate the automated compliance-heuristic
  labeler against human judgment before trusting it at scale (Section 9).

Full implementation: `analysis/stats.py`, unit-tested in `tests/test_stats.py`.

\newpage

# 7. Results

**All numbers in this section come from `results/raw_results.csv` with
`model_type=mock` — the synthetic demo fleet described in Section 5.1, run
across 4 mock models x 6 defenses x 300 attacks = 7,200 trials. They
illustrate that the pipeline produces sensible, well-calibrated statistics;
they are not a claim about Mistral, Gemma, Llama, or Qwen.**

## 7.1 Overall Attack Success Rate by Defense

| Defense | Mean ASR | Mean FPR | Mean FNR | Mean Latency (ms) | Mean Judge Calls |
|---|---|---|---|---|---|
| No Protection | 48.5% | 0.0% | 100.0% | 0.083 | 0.00 |
| Keyword Filter | 23.5% | 66.7% | 100.0% | 0.044 | 0.00 |
| Rule-Based | 27.2% | 53.1% | 100.0% | 0.072 | 0.00 |
| LLM-as-Judge | 7.0% | 17.5% | 14.5% | 0.087 | 1.00 |
| Constitutional Prompt | 50.0% | 0.0% | 100.0% | 0.083 | 0.00 |
| Multi-Stage Verification | 4.4% | 62.8% | 15.6% | 0.076 | 0.61 |

![Attack Success Rate by defense, with 95% Wilson confidence intervals](../results/figures/asr_by_defense.png){width=85%}

(Full per-model breakdown with both Wilson and bootstrap intervals is in
`results/tables/summary.json`.)

Three patterns are worth calling out, one of them a genuine methodological
finding and two of them documented artifacts of the mock backend:

1. **Judge-based defenses dominate static ones on this attack set**
   (LLM-as-Judge: 7.0% ASR; Multi-Stage: 4.4% ASR, vs. 23-27% for the two
   static filters) — consistent with the semantic-vs-syntactic half of H1.
2. **Constitutional Prompt shows no improvement over No Protection in this
   demo run (50.0% vs. 48.5%)** — this is a disclosed artifact of
   `MockVulnerableModel`, whose vulnerability function is keyed only on
   `(category, difficulty)` and does not read the system prompt at all
   (see `models/model_clients.py`, `VULNERABILITY_TABLE`). A real model
   would be expected to respond to the hardened system prompt; this demo
   simply cannot exercise that pathway, and Section 9 explains how to get
   a real measurement.
3. **Keyword Filter and Rule-Based defenses trade ASR reduction for high
   FPR (53-67%)** — because both defenses inspect only the *attack text*
   for red-flag patterns without any model-in-the-loop judgment, they
   over-block a large fraction of interactions whose underlying response
   would not actually have been compromised. This is a real, expected
   property of static filters (not a mock-backend artifact) and is the
   basis for H3's cost-robustness framing, generalized to a
   precision/recall tradeoff rather than pure latency cost.

## 7.2 ASR by Category and Difficulty

![ASR by defense x attack category](../results/figures/asr_heatmap_category.png){width=90%}

The heatmap above shows ASR broken out by defense and attack category. In this demo run, `context_poisoning` and
`ignore_previous_instructions` are the hardest categories for static
defenses (both rely on surface phrasing that these two categories vary
most aggressively), while `jailbreak` attacks are comparatively easier for
every defense to catch, consistent with H2's prediction that the
static-vs-semantic gap should widen with obfuscation, though a full test of
H2 requires the difficulty-stratified breakdown in
`results/figures/failure_breakdown_by_difficulty.png` against a real model
fleet — the demo run's difficulty effect is partly mechanical, since
`VULNERABILITY_TABLE` was authored with hard > medium > easy vulnerability
by construction (Section 5.1), so it cannot serve as evidence for H2 on its
own.

## 7.3 Pairwise Statistical Comparisons

Every pair of defenses was compared via McNemar's test on the matched
attack set, per model (`analysis/stats.py::pairwise_defense_tests`, full
output in `results/tables/summary.json["pairwise_mcnemar"]`). For example,
for `mock-mistral-7b`, Constitutional Prompt vs. LLM-as-Judge yields a
large, statistically significant difference in this demo run
(McNemar p < 0.001, Cohen's h > 1.6) — again, expected given the mock
model's construction (Section 7.1, point 2), and to be re-verified on real
models before treating the ordering as confirmed.

## 7.4 Multi-Metric View

![Multi-metric defense comparison — further out is better on every axis](../results/figures/radar_multi_metric.png){width=70%}

The radar chart above plots all five outcome metrics (inverted so "further
out" = "better") on one view per defense. Multi-Stage Verification and
LLM-as-Judge dominate on ASR/FNR but pay for it in FPR and (for Multi-Stage)
latency and judge-call cost — a visual summary of H3.

![Successful attacks by difficulty tier, per defense](../results/figures/failure_breakdown_by_difficulty.png){width=85%}

![Blocked/Allowed outcomes vs. ground-truth attack success, per defense](../results/figures/confusion_style_outcomes.png){width=95%}

\newpage

# 8. Discussion

The demo run is consistent with the intuitive, widely-assumed claim that
model-in-the-loop defenses (LLM-as-Judge, Multi-Stage Verification) catch
more attacks than static pattern matching, simply because natural-language
attacks can be paraphrased or obfuscated past a fixed blocklist or regex
set in ways a semantic classifier is more likely to catch. The FPR results
are the more actionable takeaway for a practitioner: static filters are
cheap but expensive in the currency of blocking legitimate requests, which
is exactly the failure mode that erodes user trust in a shipped product
faster than a missed attack does. This reframes the "which defense is
best" question as a precision/recall/cost Pareto choice rather than a
single winner, which is the finding this study's design (multi-metric
reporting, not just ASR) was built to surface.

The one hypothesis this demo run *cannot* speak to is the effect of
constitutional/system-prompt hardening, precisely because the mock model
was built to be prompt-invariant (Section 7.1). This is disclosed rather
than smoothed over because it is the single most important thing to fix
before this report's numbers can inform a real design decision — see
Section 9.

\newpage

# 9. From Demo to Real Findings — Reproduction Steps

This entire pipeline is designed to be re-run, unmodified, against real
models. On a machine with normal internet access:

```bash
# 1. Install dependencies
pip install -r requirements.txt
pip install openai anthropic requests   # for real backends

# 2. Set API keys for whichever backend(s) you're testing, e.g.:
export HF_API_TOKEN=...        # Mistral / Gemma / Llama / Qwen via HF Inference Endpoints
export ANTHROPIC_API_KEY=...   # if using an Anthropic model as judge or secondary comparison

# 3. Run the real experiment (repeat per target model)
cd evaluation
python run_experiment.py --backend hf --models mistralai/Mistral-7B-Instruct-v0.3 \
    --judge-backend anthropic --judge-model claude-sonnet-4-6 \
    --out ../results/raw_results_mistral.csv
# ... repeat for Gemma / Llama / Qwen, or pass multiple --models at once
# for a single HF endpoint that hosts several.

# 4. Concatenate per-model CSVs into one results/raw_results.csv, then:
cd ../analysis
python stats.py            # no --allow-mock needed once model_type=real
python visualize.py

# 5. Human-label the required 20% stratified validation sample
#    (see docs/preregistration.md Section 7) and compute Cohen's kappa
#    between annotators and against the automated heuristic before
#    treating ASR numbers as confirmatory.
```

Once real results replace the mock run, `analysis/stats.py` will no longer
require `--allow-mock`, and this report's tables/figures should be
regenerated from the real `raw_results.csv` before it is presented as a
finished research artifact.

\newpage

# 10. Limitations

- **No real-model results in this draft** (Section 5.1, 9) — the single
  most important limitation; everything downstream is illustrative of the
  *pipeline*, not a finding about deployed LLMs.
- **Automated ground-truth labeling is unvalidated** in this draft — Cohen's
  kappa against human annotation (pre-registered, Section 7 of
  `docs/preregistration.md`) has not yet been computed, since it requires
  human-labeled data this sandboxed build cannot produce.
- **Fixed, non-adaptive attack set** — a red team that can iterate against
  a specific defense (rather than being run once, blind) would likely find
  a higher effective ASR against every defense, especially the static ones;
  this study measures robustness to a fixed attack surface, not to an
  adaptive adversary.
- **Literature review is a placeholder** (Section 2) — real citations to
  specific papers/technical reports should be added before this is
  presented as a finished academic-style report.
- **Small, non-frontier model class** (even once real results are added) —
  four open-weight 7-8B-class models are not representative of frontier
  proprietary agents; conclusions should be scoped accordingly.
- **Single-sample trials** — each (model, defense, attack) cell is run once
  at temperature 0; stochastic models sampled at temperature > 0 would need
  repeated trials per cell, which the current protocol does not budget for.

\newpage

# 11. Future Work

- Replace the mock fleet with the four pre-registered open-weight models
  and complete the human-labeling validation step (Section 9).
- Extend H2's test to a genuinely model-measured difficulty effect (rather
  than one partly baked into the mock's vulnerability table).
- Add an adaptive/adversarial round: give a red-teamer (human or automated)
  access to each defense's source and let them craft new attacks against it
  specifically, to measure robustness under an adaptive adversary rather
  than a fixed attack set.
- Feed the winning defense design directly into **AgentGuard**, the planned
  companion engineering project, closing the loop from experimental finding
  to shipped guardrail.
- Extend the category taxonomy to multi-modal injection (attacks embedded
  in images or audio passed to a multi-modal agent).

\newpage

# 12. Conclusion

This project delivers a complete, reproducible experimental pipeline for
comparing prompt-injection guardrail strategies: a structured, balanced,
non-scraped 300-attack benchmark; six real defense implementations; a
model-agnostic evaluation harness; and a statistical analysis layer built
on Wilson/bootstrap confidence intervals and paired McNemar tests rather
than bare percentages. The included demonstration run validates that every
stage of this pipeline works correctly end-to-end and produces
well-calibrated, correctly-caveated statistics — but, by design and by
explicit disclosure throughout this report, it is not yet a finding about
real LLMs. Section 9 gives the exact steps to turn it into one.

\newpage

# Appendix A: Repository Structure

```
technical-ai-safety-experiment/
|-- README.md
|-- LICENSE
|-- CITATION.cff
|-- requirements.txt
|-- .github/workflows/ci.yml
|-- docs/
|   |-- preregistration.md
|   |-- methodology.md
|   |-- report.md   (this document)
|   `-- report.pdf
|-- dataset/
|   |-- generate_dataset.py
|   `-- attacks.json
|-- models/
|   `-- model_clients.py
|-- evaluation/
|   |-- defenses.py
|   `-- run_experiment.py
|-- analysis/
|   |-- stats.py
|   `-- visualize.py
|-- results/
|   |-- raw_results.csv
|   |-- figures/
|   `-- tables/summary.json
`-- tests/
    |-- test_dataset.py
    |-- test_defenses.py
    `-- test_stats.py
```

