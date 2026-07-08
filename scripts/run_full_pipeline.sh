#!/usr/bin/env bash
# Convenience wrapper: regenerate datasets, run the mock pipeline end to
# end, and produce all figures + the summary table. Mirrors the Quickstart
# section of the README step by step.
set -euo pipefail

python datasets/generate_dataset.py

python -m evaluation.run_experiment --backend mock --judge-backend mock \
  --out results/raw/raw_results.csv

python -m evaluation.statistics --allow-mock
python -m evaluation.visualization

echo "Pipeline complete. See results/tables/summary.json and results/figures/."
