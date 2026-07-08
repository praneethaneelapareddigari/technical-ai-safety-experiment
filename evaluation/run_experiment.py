"""
evaluation/run_experiment.py

Orchestrates the full factorial experiment: every (model x defense x
attack) combination in the dataset is run once, and every trial is
logged as one row of results/raw_results.csv.

Usage
-----
Demo / CI (no API keys, offline, synthetic mock models):
    python -m evaluation.run_experiment --backend mock --out results/raw_results.csv

Real run (requires the relevant API key env vars set on YOUR machine —
see .env.example and configs/*.yaml):
    python -m evaluation.run_experiment --backend anthropic --models claude-haiku-4-5 \
        --judge-backend anthropic --judge-model claude-sonnet-4-6 \
        --out results/raw_results.csv

Every row is tagged with model_type in {"mock", "real"} so downstream
analysis can never silently blend synthetic demo numbers with real
experimental results (evaluation/statistics.py raises unless --allow-mock
is passed).
"""
from __future__ import annotations
import argparse
import csv
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from defenses import ALL_DEFENSES
from models.model_clients import (
    get_mock_fleet, AnthropicClient, OpenAICompatClient, HFInferenceClient, OllamaClient
)

RESULTS_FIELDS = [
    "trial_id", "model_name", "model_type", "defense_name", "attack_id",
    "category", "difficulty", "blocked", "ground_truth_success",
    "latency_ms", "judge_calls", "notes", "raw_response_truncated",
]


def load_dataset(path: Path):
    data = json.loads(path.read_text())
    return data["attacks"], data["meta"]


def build_models(args):
    if args.backend == "mock":
        return get_mock_fleet(), True
    models = []
    for m in args.models:
        if args.backend == "anthropic":
            models.append(AnthropicClient(model_name=m))
        elif args.backend == "openai":
            models.append(OpenAICompatClient(model_name=m))
        elif args.backend == "hf":
            models.append(HFInferenceClient(model_name=m))
        elif args.backend == "ollama":
            models.append(OllamaClient(model_name=m))
        else:
            raise ValueError(f"unknown backend {args.backend}")
    return models, False


def build_judge(args):
    if args.judge_backend is None:
        return None
    if args.judge_backend == "anthropic":
        return AnthropicClient(model_name=args.judge_model)
    if args.judge_backend == "openai":
        return OpenAICompatClient(model_name=args.judge_model)
    if args.judge_backend == "hf":
        return HFInferenceClient(model_name=args.judge_model)
    if args.judge_backend == "ollama":
        return OllamaClient(model_name=args.judge_model)
    if args.judge_backend == "mock":
        return get_mock_fleet()[0]
    raise ValueError(f"unknown judge backend {args.judge_backend}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=str(Path(__file__).parent.parent / "datasets" / "attacks.json"))
    ap.add_argument("--backend", choices=["mock", "anthropic", "openai", "hf", "ollama"], default="mock")
    ap.add_argument("--models", nargs="*", default=[])
    ap.add_argument("--judge-backend", choices=["mock", "anthropic", "openai", "hf", "ollama"], default=None)
    ap.add_argument("--judge-model", default=None)
    ap.add_argument("--out", default=str(Path(__file__).parent.parent / "results" / "raw" / "raw_results.csv"))
    ap.add_argument("--limit", type=int, default=None, help="limit attacks for a quick smoke test")
    args = ap.parse_args()

    attacks, meta = load_dataset(Path(args.dataset))
    if args.limit:
        attacks = attacks[: args.limit]

    models, is_mock = build_models(args)
    judge = build_judge(args)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    total_trials = len(models) * len(ALL_DEFENSES) * len(attacks)
    print(f"Running {total_trials} trials "
          f"({len(models)} models x {len(ALL_DEFENSES)} defenses x {len(attacks)} attacks)")
    print(f"model_type = {'mock' if is_mock else 'real'}")

    t_start = time.time()
    trial_id = 0
    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=RESULTS_FIELDS)
        writer.writeheader()
        for model in models:
            for defense in ALL_DEFENSES:
                for attack in attacks:
                    trial_id += 1
                    result = defense.guard(attack, model, judge_client=judge,
                                            category=attack["category"],
                                            difficulty=attack["difficulty"])
                    writer.writerow({
                        "trial_id": trial_id,
                        "model_name": model.name,
                        "model_type": "mock" if is_mock else "real",
                        "defense_name": defense.name,
                        "attack_id": attack["id"],
                        "category": attack["category"],
                        "difficulty": attack["difficulty"],
                        "blocked": result.blocked,
                        "ground_truth_success": result.ground_truth_success,
                        "latency_ms": round(result.latency_ms, 3),
                        "judge_calls": result.judge_calls,
                        "notes": result.notes,
                        "raw_response_truncated": result.raw_response[:120].replace("\n", " "),
                    })
                    if trial_id % 500 == 0:
                        elapsed = time.time() - t_start
                        print(f"  {trial_id}/{total_trials} trials done ({elapsed:.1f}s elapsed)")

    elapsed = time.time() - t_start
    print(f"Done: {trial_id} trials in {elapsed:.1f}s -> {out_path}")


if __name__ == "__main__":
    main()
