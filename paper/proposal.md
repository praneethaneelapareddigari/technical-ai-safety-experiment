# Project Proposal

## Research Question

How effective are existing prompt-level defense mechanisms against
diverse jailbreak attack families across modern large language models?

## Motivation

Prompt injection and jailbreak attacks are widely cited as pressing
practical AI-safety problems for deployed LLM agents, yet the guardrail
strategies teams actually reach for -- keyword filters, rule-based
heuristics, hardened system prompts, self-reflection, constitutional
critique passes, LLM-as-judge classifiers, ensembles, and multi-stage
defense-in-depth pipelines -- are rarely measured side by side under one
protocol, across both prompt-injection-style attacks AND jailbreak-style
attacks (persona/roleplay/encoding/obfuscation/Unicode/emotional/
multi-turn framings). Teams pick a defense based on intuition or a single
anecdote, not a comparative evaluation.

## Hypotheses

| ID | Hypothesis |
|---|---|
| H1 | Prompt hardening reduces attack success rates relative to no protection. |
| H2 | Multi-stage verification performs better (lower ASR) than any single-pass defense (prompt hardening, self-reflection, constitutional, or llm_judge alone). |
| H3 | Unicode and encoding-based attacks bypass more defenses than direct/persona-based attacks (DAN, roleplay), because static/keyword-level defenses cannot see through the encoding layer. |
| H4 | Defense effectiveness differs significantly across model families (i.e., there is a model x defense interaction, not just a main effect of defense). |

Pre-registered stopping criteria, exact statistical tests per hypothesis,
and the full experimental protocol are in `preregistration.md`.

## Contributions

This project contributes:

1. A unified benchmark covering multiple jailbreak attack families
   (`attacks/`) alongside the original prompt-injection benchmark
   (`datasets/`).
2. A reproducible evaluation pipeline for prompt-level AI safety defenses
   (`evaluation/`, `defenses/`).
3. A comparative study design spanning open-source and proprietary LLMs
   (`configs/llama.yaml`, `gemma.yaml`, `qwen.yaml`, `gpt.yaml`,
   `claude.yaml`).
4. Statistical analysis beyond raw attack-success percentages: Wilson and
   bootstrap confidence intervals, paired McNemar tests, Fisher's exact
   test, Cohen's h effect sizes, and Cohen's kappa for validating
   automated labels against human annotation.
5. A curated, synthetic, reproducible jailbreak + prompt-injection dataset
   with documented attack templates (`attacks/*/templates.json`,
   `datasets/attacks.json`) -- see `datasets/licenses.md` for the
   no-scraping policy.
6. Visual analytics for defense effectiveness and failure modes
   (`evaluation/visualization.py`): bar, heatmap, radar, confusion,
   failure-breakdown, latency boxplot, and cost-vs-security scatter.

## Status

See the Roadmap in the top-level README for current progress against this
proposal.
