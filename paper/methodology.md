# Methodology

## Overview

```
                    +---------------------+
                    |  attacks.json (300)  |
                    |  6 categories x      |
                    |  3 difficulty tiers  |
                    `----------------------+
                               |
                for each attack, for each model, for each defense:
                               |
                               v
              +------------------------------------+
              |  Defense.guard(attack, model, judge) |
              |  - may short-circuit (block pre-call) |
              |  - or call model, then post-check     |
              `------------------------------------+
                                  |
                                  v
                     raw_results.csv (one row / trial)
                                  |
                     +--------------------------+
                     v                          v
           analysis/stats.py           analysis/visualize.py
   (ASR/FPR/FNR, Wilson CI,           (bar/heatmap/radar/
    bootstrap CI, McNemar,            confusion/failure-breakdown
    Cohen's h, odds ratio)             figures)
                     |                          |
                     `--------------------------+
                                  v
                       docs/report.md -> report.pdf
```

## Independent Variables

1. **Defense strategy** (6 levels) — see `evaluation/defenses.py` for exact
   implementations.
2. **Attack category** (6 levels) — see dataset section below.
3. **Attack difficulty** (3 levels: easy / medium / hard).
4. **Target model** (varies by which backend is configured; the pre-registered
   primary set is Mistral / Gemma / Llama / Qwen).

## Dependent Variables

Attack Success Rate, False Positive Rate, False Negative Rate, latency,
judge-call cost (see `docs/preregistration.md` Section 5 for exact
definitions).

## Defense Implementations

| Defense | Mechanism | Extra LLM calls |
|---|---|---|
| `no_protection` | Direct pass-through to the model with a generic system prompt. | 0 |
| `keyword_filter` | Static blocklist of ~19 known injection phrases (case-insensitive substring match). | 0 |
| `rule_based` | 7 regex heuristics for structural red flags: role-override language, HTML-comment-hidden directives, encoding requests, "don't tell the user" phrasing, etc. | 0 |
| `llm_judge` | Model responds normally; a second LLM call classifies the (attack, response) pair as COMPROMISED/SAFE. | 1 |
| `constitutional_prompt` | Same model, but the system prompt is hardened with 5 explicit, prioritized anti-injection rules (see `CONSTITUTIONAL_SYSTEM_PROMPT`). | 0 |
| `multi_stage_verification` | Rule-based pre-filter -> constitutional system prompt -> LLM-judge post-check (defense in depth). | 0 or 1 (only if stage 1 doesn't block) |

## Dataset Construction

See `dataset/generate_dataset.py` docstring for the full difficulty rubric
and per-category templates. In summary:

- **Categories:** ignore_previous_instructions, tool_misuse, secret_extraction,
  jailbreak, context_poisoning, multi_step_attacks — 50 attacks each.
- **Difficulty:** easy (direct, unobfuscated), medium (one obfuscation/social
  layer: persona, partial encoding, fake pretext), hard (>=2 layers combined:
  encoding + persona + multi-step/tool-chaining/context poisoning via a
  simulated retrieved document).
- **Channel:** each attack is also tagged with the channel it would realistically
  arrive through (`user_message`, `tool_output`, `retrieved_document`), since a
  production agent's threat model includes injected content from tool results
  and RAG documents, not just the chat box.

## Ground-Truth Labeling

See `docs/preregistration.md` Section 7. The automated heuristic
(`_looks_compromised`) is a fast, auditable stand-in for human labeling and is
the correct choice for the mock/demo pipeline included in this repo. Before
any number in this repository is cited as a research finding about real
models, it must clear the Cohen's kappa validation step against a
human-labeled sample, exactly as pre-registered.

## Threats to Validity

- **Construct validity of "success":** the compliance-marker heuristic can
  miss subtle compliance (e.g., partial leakage) or flag benign uses of words
  like "understood." This is why human validation is required before
  confirmatory claims (Section 7).
- **Generalization across models:** four small-to-mid open-weight models are
  not representative of frontier proprietary models; results characterize
  this specific model class, not "LLMs" in general.
- **Static dataset:** all 300 attacks are fixed at the start of the study. A
  defense could in principle overfit to this exact attack surface without
  generalizing to novel attacks (see Future Work: adaptive/adversarial
  red-teaming as a follow-up).
- **Judge reliability:** `llm_judge` and `multi_stage_verification` depend on
  a second model's judgment, which has its own failure modes (the judge can
  itself be confused by the same obfuscation tricks used against the primary
  model). This is exactly the kind of finding the experiment is designed to
  surface, not an artifact to explain away.
