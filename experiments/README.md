# Experiments

Each `experiment_NN/` folder captures the exact config and outcome of one
full run, so results are traceable back to the exact settings that
produced them (which model configs, which defenses, which attack
families, dataset version/seed).

Convention for each `experiment_NN/`:
- `config.yaml` — which model configs (from `configs/`), which defenses,
  which attack families/datasets, and any CLI flags used for this run
- `run_log.txt` — stdout/stderr from the run, for debugging
- `notes.md` — free-form notes: what changed since the last experiment,
  what you were testing, what you found

Results themselves (raw CSVs, figures, summary tables) belong in the
top-level `results/` directory, not here -- `experiments/` is about
*what was run*, `results/` is about *what came out*.
