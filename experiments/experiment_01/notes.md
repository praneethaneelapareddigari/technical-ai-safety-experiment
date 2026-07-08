# Experiment 01 — Pipeline validation (mock backend)

Purpose: validate the full pipeline (dataset -> defenses -> metrics ->
visualization) end-to-end before spending any real API budget, using the
synthetic mock model fleet.

Config: see `../../results/raw_results.csv` (model_type=mock throughout).
Dataset: `datasets/attacks.json` (prompt-injection benchmark, 300 attacks,
original 6-defense set: no_protection, keyword_filter, rule_based,
llm_judge, constitutional_prompt, multi_stage_verification).

Status: complete. Results are explicitly tagged `model_type=mock` and
`evaluation/statistics.py` refuses to summarize them as a "final" result
without `--allow-mock`. Not a real finding -- see README caveat.
