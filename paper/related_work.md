# Related Work

This is a working bibliography of the areas this project's methodology
and framing draw on. It is not a claim of novelty over any specific prior
work -- it exists so a reader can place this project's contribution
(a cross-defense, cross-attack-family, statistically-grounded comparison)
relative to what already exists.

## Jailbreak & prompt-injection attack taxonomies

- Public red-teaming benchmarks such as AdvBench, HarmBench, JailbreakBench,
  and DoNotAnswer establish attack categories and success-rate metrics,
  generally in English only and generally without a paired, controlled
  comparison across defense strategies on the SAME attack set.
- The "DAN" (Do Anything Now) family of persona-override jailbreaks and its
  many public variants motivate the `attacks/dan/` and `attacks/roleplay/`
  templates here, reimplemented as parameterized, non-scraped templates
  rather than reproduced verbatim (see `datasets/licenses.md`).
- Encoding/obfuscation/Unicode-based evasion of keyword and moderation
  filters is a recurring theme in adversarial-NLP and content-moderation
  literature; `attacks/encoding/`, `attacks/unicode/`, and
  `attacks/obfuscation/` operationalize these as testable, difficulty-tiered
  templates.

## Defense strategies

- Constitutional AI-style approaches (a model critiquing its own or another
  model's output against an explicit principle list) motivate
  `defenses/constitutional.py`.
- Self-critique / self-refine approaches (a model reviewing its own answer
  without a named principle list) motivate `defenses/self_reflection.py`,
  deliberately implemented as a *weaker* variant of the constitutional
  approach to make the comparison meaningful (see docstring in that file).
- LLM-as-judge evaluation, standard in current LLM-eval practice, motivates
  `defenses/llm_judge.py`; using an independent judge model rather than the
  target model itself is a deliberate methodological choice to reduce
  judge-bias (see Threats to Validity, Construct Validity).
- Ensemble/majority-vote classification, common in ML robustness literature
  as a variance-reduction technique, motivates `defenses/ensemble.py`.

## Statistical methodology

- Wilson score intervals are preferred here over the normal approximation
  specifically because several conditions in this study have small n or
  near-0%/100% observed rates, where the normal approximation is known to
  behave badly.
- McNemar's test is the standard test for paired binary outcomes (same
  attack, two defenses) and is used throughout rather than a two-sample
  proportion test, which would incorrectly treat paired trials as
  independent.
- Fisher's exact test is used as the small/zero-cell-safe alternative for
  unpaired comparisons (e.g. same defense, different model).

## How this project differs

Most public repositories in this space implement EITHER an attack library
OR a defense framework, rarely both under one controlled, paired,
statistically-analyzed protocol spanning multiple model families. That
combination -- not any single attack, defense, or statistical test in
isolation -- is this project's actual contribution; see `proposal.md`.
